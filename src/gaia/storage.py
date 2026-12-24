"""SQLite persistence with parameterized queries and per-operation connections."""
from __future__ import annotations
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from .models import Message, Session

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Store:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        if str(self.database_path) == ":memory:":
            raise ValueError("GAIA requires a file-backed SQLite database so sessions persist across requests")
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.initialize()
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_messages_session_id_id ON messages(session_id, id);
                CREATE INDEX IF NOT EXISTS idx_sessions_updated_at ON sessions(updated_at DESC);
            """)

    def create_session(self, title: str = "New conversation") -> Session:
        session_id = str(uuid.uuid4())
        timestamp = utc_now()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO sessions(id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (session_id, title[:80], timestamp, timestamp),
            )
        return Session(session_id, title[:80], timestamp, timestamp, 0)

    def get_session(self, session_id: str) -> Session | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count "
                "FROM sessions s LEFT JOIN messages m ON m.session_id = s.id "
                "WHERE s.id = ? GROUP BY s.id", (session_id,),
            ).fetchone()
        return self._session(row) if row else None

    def list_sessions(self, limit: int = 30) -> list[Session]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count "
                "FROM sessions s LEFT JOIN messages m ON m.session_id = s.id "
                "GROUP BY s.id ORDER BY s.updated_at DESC LIMIT ?", (limit,),
            ).fetchall()
        return [self._session(row) for row in rows]

    def add_message(self, session_id: str, role: str, content: str) -> Message:
        if role not in {"user", "assistant"}:
            raise ValueError("Unsupported message role")
        timestamp = utc_now()
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO messages(session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (session_id, role, content, timestamp),
            )
            connection.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (timestamp, session_id))
            if role == "user":
                row = connection.execute("SELECT title FROM sessions WHERE id = ?", (session_id,)).fetchone()
                if row and row["title"] == "New conversation":
                    title = " ".join(content.split())[:77]
                    if len(content) > 77:
                        title = title.rstrip() + "…"
                    connection.execute("UPDATE sessions SET title = ? WHERE id = ?", (title or "New conversation", session_id))
            message_id = int(cursor.lastrowid)
        return Message(message_id, session_id, role, content, timestamp)

    def list_messages(self, session_id: str, limit: int = 100) -> list[Message]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, session_id, role, content, created_at FROM messages "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?", (session_id, limit),
            ).fetchall()
        return [self._message(row) for row in reversed(rows)]

    def overview(self) -> dict[str, int]:
        with self._connection() as connection:
            sessions = connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            messages = connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        return {"sessions": int(sessions), "messages": int(messages)}

    @staticmethod
    def _session(row: sqlite3.Row) -> Session:
        return Session(row["id"], row["title"], row["created_at"], row["updated_at"], int(row["message_count"]))

    @staticmethod
    def _message(row: sqlite3.Row) -> Message:
        return Message(int(row["id"]), row["session_id"], row["role"], row["content"], row["created_at"])

def as_dict(value: Session | Message) -> dict[str, Any]:
    return {field: getattr(value, field) for field in value.__dataclass_fields__}
