import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.gaia.storage import Store

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "memory.sqlite3"
        self.store = Store(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_searches_across_sessions_and_excludes_current_session(self):
        earlier = self.store.create_session()
        self.store.add_message(earlier.id, "user", "The quarterly risk model uses scenario analysis.")
        current = self.store.create_session()
        self.store.add_message(current.id, "user", "quarterly risk model follow-up")
        results = self.store.search_memory("quarterly risk model", exclude_session_id=current.id)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["session_id"], earlier.id)
        self.assertIn("scenario analysis", results[0]["content"])

    def test_search_uses_parameterized_fallback_when_fts_is_unavailable(self):
        earlier = self.store.create_session()
        self.store.add_message(earlier.id, "assistant", "A local fallback stores project architecture notes.")
        self.store._fts_enabled = False
        results = self.store.search_memory("project architecture")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["role"], "assistant")

    def test_search_is_bounded_and_ignores_empty_queries(self):
        session = self.store.create_session()
        for index in range(12):
            self.store.add_message(session.id, "user", f"memory topic alpha record {index}")
        self.assertEqual(self.store.search_memory("   "), [])
        self.assertLessEqual(len(self.store.search_memory("memory topic", limit=50)), 10)

    def test_migrates_existing_session_database_without_data_loss(self):
        legacy = Path(self.temp_dir.name) / "legacy.sqlite3"
        connection = sqlite3.connect(legacy)
        connection.executescript("""
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY, title TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL, created_at TEXT NOT NULL
            );
        """)
        connection.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?)",
            ("legacy-session", "Legacy", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO messages(session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            ("legacy-session", "user", "Persisted quantum computing note", "2026-01-01T00:00:00+00:00"),
        )
        connection.commit()
        connection.close()
        migrated = Store(legacy)
        self.assertEqual(migrated.get_session("legacy-session").message_count, 1)
        self.assertEqual(migrated.search_memory("quantum computing")[0]["id"], 1)
        migrated.record_audit_event("test.migrated", details={"ok": True})
        self.assertEqual(migrated.list_audit_events(1)[0]["event_type"], "test.migrated")

if __name__ == "__main__":
    unittest.main()
