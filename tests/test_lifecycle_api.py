import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from src.gaia.agent import Agent
from src.gaia.config import Settings
from src.gaia.reasoner import LocalReasoner
from src.gaia.server import create_server
from src.gaia.storage import Store


class LifecycleApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(
            host="127.0.0.1",
            port=0,
            database_path=Path(self.temp_dir.name) / "lifecycle.sqlite3",
            api_token="test-token",
            rate_limit=100,
        )
        self.store = Store(settings.database_path)
        self.server = create_server(settings, Agent(self.store, LocalReasoner()))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp_dir.cleanup()

    def request(self, method, path, token="test-token"):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        connection.request(method, path, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        body = json.loads(raw.decode("utf-8")) if raw else {}
        status = response.status
        connection.close()
        return status, body

    def test_readiness_endpoint_reflects_database_health(self):
        status, body = self.request("GET", "/api/health/ready", token="")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ready")
        self.assertEqual(body["checks"]["database"], "ok")

        self.store.health_check = lambda: False
        status, body = self.request("GET", "/api/health/ready", token="")
        self.assertEqual(status, 503)
        self.assertEqual(body["status"], "not_ready")
        self.assertEqual(body["checks"]["database"], "error")

    def test_delete_session_requires_authentication_and_cleans_related_data(self):
        session = self.store.create_session()
        self.store.add_message(
            session.id,
            "user",
            "Aurora energy forecast uses hourly solar generation profiles.",
        )
        self.store.record_audit_event("agent.request.received", session.id, {"character_count": 64})

        status, _ = self.request("DELETE", f"/api/sessions/{session.id}", token="")
        self.assertEqual(status, 401)
        self.assertIsNotNone(self.store.get_session(session.id))

        status, body = self.request("DELETE", f"/api/sessions/{session.id}")
        self.assertEqual(status, 200)
        self.assertTrue(body["deleted"])
        self.assertEqual(body["session_id"], session.id)
        self.assertIsNone(self.store.get_session(session.id))
        self.assertEqual(self.store.search_memory("Aurora energy forecast"), [])
        self.assertEqual(self.store.list_audit_events(10), [])

        status, body = self.request("GET", f"/api/sessions/{session.id}")
        self.assertEqual(status, 404)
        status, body = self.request("DELETE", f"/api/sessions/{session.id}")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
