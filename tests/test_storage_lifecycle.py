import tempfile
import unittest
from pathlib import Path

from src.gaia.storage import Store


class StorageLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp_dir.name) / "gaia.sqlite3", audit_retention=2)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_audit_retention_keeps_only_the_latest_configured_events(self):
        for index in range(4):
            self.store.record_audit_event(
                f"retention.event.{index}",
                details={"sequence": index},
            )
        events = self.store.list_audit_events(10)
        self.assertEqual(
            [event["event_type"] for event in events],
            ["retention.event.3", "retention.event.2"],
        )

    def test_health_check_reports_database_ready(self):
        self.assertTrue(self.store.health_check())

    def test_delete_session_cascades_messages_index_and_audit(self):
        session = self.store.create_session()
        self.store.add_message(
            session.id,
            "user",
            "Aurora energy forecast uses hourly solar generation profiles.",
        )
        self.store.record_audit_event(
            "agent.request.received",
            session.id,
            {"character_count": 64},
        )
        self.store.record_audit_event(
            "workflow.created",
            details={"workflow_id": "independent-workflow"},
        )

        self.assertEqual(len(self.store.search_memory("Aurora energy forecast")), 1)
        self.assertTrue(self.store.delete_session(session.id))
        self.assertFalse(self.store.delete_session(session.id))
        self.assertIsNone(self.store.get_session(session.id))
        self.assertEqual(self.store.list_messages(session.id), [])
        self.assertEqual(self.store.search_memory("Aurora energy forecast"), [])

        events = self.store.list_audit_events(10)
        self.assertEqual([event["event_type"] for event in events], ["workflow.created"])
        self.assertEqual(self.store.overview()["sessions"], 0)


if __name__ == "__main__":
    unittest.main()
