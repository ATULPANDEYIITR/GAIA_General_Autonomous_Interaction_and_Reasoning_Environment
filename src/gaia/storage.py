"""SQLite persistence, indexed conversation memory, workflow state, and audit events."""
from __future__ import annotations

import json
import os
import re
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
    STOP_WORDS = {
        "a", "about", "after", "all", "also", "am", "an", "and", "any", "are", "as", "at",
        "be", "because", "been", "before", "being", "between", "but", "by", "can", "could",
        "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "here", "him",
        "his", "how", "i", "if", "in", "into", "is", "it", "its", "just", "may", "me", "might",
        "more", "most", "my", "no", "not", "of", "on", "or", "our", "out", "please", "should",
        "so", "some", "such", "than", "that", "the", "their", "them", "then", "there", "these",
        "they", "this", "those", "to", "too", "up", "us", "was", "we", "were", "what", "when",
        "where", "which", "who", "will", "with", "would", "you", "your", "recall", "remember",
        "tell", "show", "find", "explain",
    }

    def __init__(self, database_path: Path | str, audit_retention: int = 10_000) -> None:
        if type(audit_retention) is not int or not 1 <= audit_retention <= 1_000_000:
            raise ValueError("Audit retention must be an integer between 1 and 1,000,000")
        self.audit_retention = audit_retention
        self.database_path = Path(database_path)
        if str(self.database_path) == ":memory:":
            raise ValueError("GAIA requires a file-backed SQLite database so sessions persist across requests")
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._fts_enabled = False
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
            # Journal mode is a database-level setting. Configure it once at
            # initialization instead of issuing the pragma on every request.
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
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
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    session_id TEXT,
                    details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_events(id DESC);
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending', 'in_progress', 'blocked', 'completed')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_workflows_updated_at ON workflows(updated_at DESC);
                CREATE TABLE IF NOT EXISTS workflow_steps (
                    id TEXT NOT NULL,
                    workflow_id TEXT NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    depends_on_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL CHECK(status IN ('pending', 'in_progress', 'blocked', 'completed')),
                    result TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(workflow_id, id),
                    UNIQUE(workflow_id, position)
                );
                CREATE INDEX IF NOT EXISTS idx_workflow_steps_order ON workflow_steps(workflow_id, position);
                """
            )
            try:
                connection.execute(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING "
                    "fts5(message_id UNINDEXED, session_id UNINDEXED, role UNINDEXED, content, tokenize='unicode61')"
                )
                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS messages_fts_insert AFTER INSERT ON messages BEGIN
                        INSERT INTO messages_fts(message_id, session_id, role, content)
                        VALUES (new.id, new.session_id, new.role, new.content);
                    END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS messages_fts_delete AFTER DELETE ON messages BEGIN
                        DELETE FROM messages_fts WHERE message_id = old.id;
                    END
                    """
                )
                connection.execute(
                    """
                    INSERT INTO messages_fts(message_id, session_id, role, content)
                    SELECT CAST(m.id AS TEXT), m.session_id, m.role, m.content
                    FROM messages m
                    WHERE NOT EXISTS (
                        SELECT 1 FROM messages_fts f WHERE f.message_id = CAST(m.id AS TEXT)
                    )
                    """
                )
                self._fts_enabled = True
            except sqlite3.OperationalError:
                self._fts_enabled = False

    def health_check(self) -> bool:
        """Return whether SQLite can read the database and its pages pass quick_check."""
        try:
            with self._connection() as connection:
                result = connection.execute("PRAGMA quick_check(1)").fetchone()
            return bool(result and result[0] == "ok")
        except sqlite3.Error:
            return False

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
        limit = max(1, min(limit, 100))
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count "
                "FROM sessions s LEFT JOIN messages m ON m.session_id = s.id "
                "GROUP BY s.id ORDER BY s.updated_at DESC LIMIT ?", (limit,),
            ).fetchall()
        return [self._session(row) for row in rows]

    def delete_session(self, session_id: str) -> bool:
        """Delete one conversation, its messages, and session-scoped audit events."""
        with self._connection() as connection:
            exists = connection.execute(
                "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if exists is None:
                return False
            connection.execute("DELETE FROM audit_events WHERE session_id = ?", (session_id,))
            connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        # The sessions foreign key cascades to messages; the FTS delete trigger
        # removes the corresponding search-index rows in the same transaction.
        return True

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
        limit = max(1, min(limit, 500))
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, session_id, role, content, created_at FROM messages "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?", (session_id, limit),
            ).fetchall()
        return [self._message(row) for row in reversed(rows)]

    def search_memory(
        self, query: str, exclude_session_id: str | None = None, limit: int = 5
    ) -> list[dict[str, Any]]:
        """Search bounded snippets from older sessions; historical content is untrusted data."""
        raw_tokens = re.findall(r"[a-zA-Z0-9_]{2,}", query.lower())
        tokens = [token for token in dict.fromkeys(raw_tokens) if token not in self.STOP_WORDS][:8]
        if not tokens:
            return []
        limit = max(1, min(limit, 10))
        with self._connection() as connection:
            if self._fts_enabled:
                match = " AND ".join(f'"{token}"' for token in tokens)
                sql = (
                    "SELECT m.id, m.session_id, m.role, m.content, m.created_at, "
                    "bm25(messages_fts) AS relevance FROM messages_fts "
                    "JOIN messages m ON m.id = CAST(messages_fts.message_id AS INTEGER) "
                    "WHERE messages_fts MATCH ?"
                )
                params: list[Any] = [match]
                if exclude_session_id:
                    sql += " AND m.session_id != ?"
                    params.append(exclude_session_id)
                sql += " ORDER BY relevance LIMIT ?"
                params.append(limit)
                try:
                    rows = connection.execute(sql, params).fetchall()
                except sqlite3.OperationalError:
                    rows = []
            else:
                clauses = ["content LIKE ?" for _ in tokens]
                params = [f"%{token}%" for token in tokens]
                sql = (
                    "SELECT id, session_id, role, content, created_at, 0.0 AS relevance "
                    "FROM messages WHERE " + " AND ".join(clauses)
                )
                if exclude_session_id:
                    sql += " AND session_id != ?"
                    params.append(exclude_session_id)
                sql += " ORDER BY id DESC LIMIT ?"
                params.append(limit)
                rows = connection.execute(sql, params).fetchall()
        return [
            {
                "id": int(row["id"]), "session_id": row["session_id"], "role": row["role"],
                "content": row["content"][:700], "created_at": row["created_at"],
            }
            for row in rows
        ]

    def overview(self) -> dict[str, int]:
        with self._connection() as connection:
            sessions = connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            messages = connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            workflows = connection.execute("SELECT COUNT(*) FROM workflows").fetchone()[0]
        return {"sessions": int(sessions), "messages": int(messages), "workflows": int(workflows)}

    def record_audit_event(
        self, event_type: str, session_id: str | None = None, details: dict[str, Any] | None = None
    ) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_.-]{1,79}", event_type):
            raise ValueError("Audit event type is invalid")
        payload = json.dumps(details or {}, ensure_ascii=False, separators=(",", ":"))[:2_000]
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO audit_events(event_type, session_id, details_json, created_at) VALUES (?, ?, ?, ?)",
                (event_type, session_id, payload, utc_now()),
            )
            connection.execute(
                "DELETE FROM audit_events WHERE id NOT IN "
                "(SELECT id FROM audit_events ORDER BY id DESC LIMIT ?)",
                (self.audit_retention,),
            )

    def list_audit_events(self, limit: int = 20) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 100))
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, event_type, session_id, details_json, created_at "
                "FROM audit_events ORDER BY id DESC LIMIT ?", (limit,),
            ).fetchall()
        output = []
        for row in rows:
            try:
                details = json.loads(row["details_json"])
            except json.JSONDecodeError:
                details = {}
            output.append({
                "id": int(row["id"]), "event_type": row["event_type"],
                "session_id": row["session_id"], "details": details,
                "created_at": row["created_at"],
            })
        return output

    def create_workflow(self, title: str, description: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
        workflow_id = str(uuid.uuid4())
        timestamp = utc_now()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO workflows(id, title, description, status, created_at, updated_at) "
                "VALUES (?, ?, ?, 'pending', ?, ?)",
                (workflow_id, title, description, timestamp, timestamp),
            )
            for position, step in enumerate(steps, start=1):
                connection.execute(
                    "INSERT INTO workflow_steps(id, workflow_id, position, title, description, depends_on_json, status, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)",
                    (step["id"], workflow_id, position, step["title"], step["description"],
                     json.dumps(step["depends_on"]), timestamp),
                )
        self.record_audit_event("workflow.created", details={"workflow_id": workflow_id, "step_count": len(steps)})
        return self.get_workflow(workflow_id) or {}

    def get_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            workflow = connection.execute("SELECT * FROM workflows WHERE id = ?", (workflow_id,)).fetchone()
            if workflow is None:
                return None
            steps = connection.execute(
                "SELECT * FROM workflow_steps WHERE workflow_id = ? ORDER BY position", (workflow_id,),
            ).fetchall()
        return {
            "id": workflow["id"], "title": workflow["title"], "description": workflow["description"],
            "status": workflow["status"], "created_at": workflow["created_at"],
            "updated_at": workflow["updated_at"],
            "steps": [
                {
                    "id": row["id"], "position": int(row["position"]), "title": row["title"],
                    "description": row["description"], "depends_on": json.loads(row["depends_on_json"]),
                    "status": row["status"], "result": row["result"], "updated_at": row["updated_at"],
                }
                for row in steps
            ],
        }

    def list_workflows(self, limit: int = 20) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 50))
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id FROM workflows ORDER BY updated_at DESC LIMIT ?", (limit,),
            ).fetchall()
        return [workflow for row in rows if (workflow := self.get_workflow(row["id"])) is not None]

    def transition_workflow_step(
        self, workflow_id: str, step_id: str, new_status: str, result: str = ""
    ) -> dict[str, Any]:
        allowed = {"pending", "in_progress", "blocked", "completed"}
        if new_status not in allowed:
            raise ValueError("Workflow status is invalid")
        if len(result) > 2_000:
            raise ValueError("Step result must be 2,000 characters or fewer")
        timestamp = utc_now()
        with self._connection() as connection:
            workflow = connection.execute("SELECT id FROM workflows WHERE id = ?", (workflow_id,)).fetchone()
            if workflow is None:
                raise KeyError("Workflow was not found")
            rows = connection.execute(
                "SELECT id, status, depends_on_json FROM workflow_steps WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchall()
            current = next((row for row in rows if row["id"] == step_id), None)
            if current is None:
                raise KeyError("Workflow step was not found")
            current_status = current["status"]
            transitions = {
                "pending": {"in_progress", "blocked"},
                "in_progress": {"completed", "blocked"},
                "blocked": {"pending"},
                "completed": set(),
            }
            if new_status not in transitions[current_status]:
                raise ValueError(f"Cannot move a {current_status} step to {new_status}")
            dependencies = json.loads(current["depends_on_json"])
            statuses = {row["id"]: row["status"] for row in rows}
            if new_status in {"in_progress", "completed"} and any(statuses.get(dep) != "completed" for dep in dependencies):
                raise ValueError("All prerequisite steps must be completed first")
            connection.execute(
                "UPDATE workflow_steps SET status = ?, result = ?, updated_at = ? "
                "WHERE workflow_id = ? AND id = ?",
                (new_status, result, timestamp, workflow_id, step_id),
            )
            updated = {**statuses, step_id: new_status}
            values = list(updated.values())
            if all(value == "completed" for value in values):
                workflow_status = "completed"
            elif "blocked" in values:
                workflow_status = "blocked"
            elif any(value in {"in_progress", "completed"} for value in values):
                workflow_status = "in_progress"
            else:
                workflow_status = "pending"
            connection.execute(
                "UPDATE workflows SET status = ?, updated_at = ? WHERE id = ?",
                (workflow_status, timestamp, workflow_id),
            )
            details = json.dumps(
                {"workflow_id": workflow_id, "step_id": step_id, "from": current_status, "to": new_status},
                separators=(",", ":"),
            )
            connection.execute(
                "INSERT INTO audit_events(event_type, session_id, details_json, created_at) "
                "VALUES ('workflow.step_transition', NULL, ?, ?)",
                (details, timestamp),
            )
        return self.get_workflow(workflow_id) or {}

    @staticmethod
    def _session(row: sqlite3.Row) -> Session:
        return Session(row["id"], row["title"], row["created_at"], row["updated_at"], int(row["message_count"]))

    @staticmethod
    def _message(row: sqlite3.Row) -> Message:
        return Message(int(row["id"]), row["session_id"], row["role"], row["content"], row["created_at"])


def as_dict(value: Session | Message) -> dict[str, Any]:
    return {field: getattr(value, field) for field in value.__dataclass_fields__}
