import tempfile
import unittest
from pathlib import Path
from src.gaia.storage import Store

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp_dir.name) / "gaia.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_persists_sessions_messages_and_counts(self):
        session = self.store.create_session()
        self.store.add_message(session.id, "user", "Hello GAIA")
        self.store.add_message(session.id, "assistant", "Hello")
        loaded = self.store.get_session(session.id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.title, "Hello GAIA")
        self.assertEqual(loaded.message_count, 2)
        self.assertEqual([item.role for item in self.store.list_messages(session.id)], ["user", "assistant"])
        self.assertEqual(self.store.overview(), {"sessions": 1, "messages": 2, "workflows": 0})

    def test_limits_session_listing(self):
        for _ in range(3):
            self.store.create_session()
        self.assertEqual(len(self.store.list_sessions(2)), 2)

    def test_rejects_ephemeral_database_path(self):
        with self.assertRaises(ValueError):
            Store(":memory:")

    def test_rejects_unsupported_roles(self):
        session = self.store.create_session()
        with self.assertRaises(ValueError):
            self.store.add_message(session.id, "system", "not allowed")

if __name__ == "__main__":
    unittest.main()
