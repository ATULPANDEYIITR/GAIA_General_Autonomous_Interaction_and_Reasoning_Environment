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


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(
            host="127.0.0.1", port=0,
            database_path=Path(self.temp_dir.name) / "http.sqlite3",
            api_token="test-token", rate_limit=100, max_body_bytes=4096,
        )
        self.server = create_server(settings, Agent(Store(settings.database_path), LocalReasoner()))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp_dir.cleanup()

    def request(self, method, path, payload=None, token="test-token"):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        result = json.loads(raw.decode("utf-8")) if raw and response.getheader("Content-Type", "").startswith("application/json") else raw.decode("utf-8", errors="replace")
        output = response.status, result, dict(response.getheaders())
        connection.close()
        return output

    def test_health_is_public_but_api_requires_token(self):
        status, body, _ = self.request("GET", "/api/health", token="")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        status, body, _ = self.request("GET", "/api/overview", token="")
        self.assertEqual(status, 401)

    def test_session_and_message_endpoints(self):
        status, body, _ = self.request("POST", "/api/sessions", {})
        self.assertEqual(status, 201)
        session_id = body["session"]["id"]
        status, body, _ = self.request("POST", f"/api/sessions/{session_id}/messages", {"message": "Calculate 8 * 9."})
        self.assertEqual(status, 201)
        self.assertIn("72", body["response"])
        status, body, _ = self.request("GET", f"/api/sessions/{session_id}")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["messages"]), 2)

    def test_rejects_invalid_json_content_type_and_missing_assets(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request("POST", "/api/sessions", body="{}", headers={"Authorization": "Bearer test-token", "Content-Type": "text/plain"})
        response = connection.getresponse()
        self.assertEqual(response.status, 400)
        response.read()
        connection.close()
        status, _, headers = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIn("Content-Security-Policy", headers)
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")

    def test_request_body_limit_and_rate_limit(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request("POST", "/api/sessions", body=b" " * 5000, headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"})
        response = connection.getresponse()
        self.assertEqual(response.status, 400)
        response.read()
        connection.close()
        for _ in range(100):
            self.assertTrue(self.server.allow_request("unit-test-client"))
        self.assertFalse(self.server.allow_request("unit-test-client"))

    def test_rejects_untrusted_host_header(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request("GET", "/api/health", headers={"Host": "attacker.example"})
        response = connection.getresponse()
        self.assertEqual(response.status, 400)
        response.read()
        connection.close()

    def test_calculator_endpoint_rejects_code(self):
        status, body, _ = self.request("POST", "/api/tools/calculator", {"expression": "__import__('os')"})
        self.assertEqual(status, 400)
        self.assertIn("Only numeric", body["error"])

    def test_memory_search_and_audit_endpoints(self):
        status, session, _ = self.request("POST", "/api/sessions", {})
        self.assertEqual(status, 201)
        session_id = session["session"]["id"]
        self.request("POST", f"/api/sessions/{session_id}/messages", {
            "message": "Our Aurora energy forecast uses hourly solar generation profiles."
        })
        status, memory, _ = self.request("GET", "/api/memory/search?q=Aurora%20energy%20forecast")
        self.assertEqual(status, 200)
        self.assertEqual(len(memory["results"]), 1)
        self.assertIn("hourly solar", memory["results"][0]["content"])
        status, audit, _ = self.request("GET", "/api/audit?limit=10")
        self.assertEqual(status, 200)
        self.assertIn("agent.response.completed", [event["event_type"] for event in audit["events"]])

    def test_workflow_endpoints_enforce_dependencies(self):
        status, body, _ = self.request("POST", "/api/workflows/from-message", {
            "message": "Build an internal portal for the operations team"
        })
        self.assertEqual(status, 201)
        workflow = body["workflow"]
        workflow_id = workflow["id"]
        steps = workflow["steps"]
        self.assertGreaterEqual(len(steps), 3)
        status, failure, _ = self.request("POST", f"/api/workflows/{workflow_id}/steps/{steps[1]['id']}", {
            "status": "in_progress"
        })
        self.assertEqual(status, 400)
        self.assertIn("prerequisite", failure["error"])
        status, result, _ = self.request("POST", f"/api/workflows/{workflow_id}/steps/{steps[0]['id']}", {
            "status": "in_progress"
        })
        self.assertEqual(status, 200)
        self.assertEqual(result["workflow"]["steps"][0]["status"], "in_progress")
        status, listing, _ = self.request("GET", "/api/workflows")
        self.assertEqual(status, 200)
        self.assertEqual(listing["workflows"][0]["id"], workflow_id)
        status, invalid, _ = self.request("POST", "/api/workflows", {
            "title": "Invalid graph",
            "description": "",
            "steps": [
                {"id": "a", "title": "A", "depends_on": ["b"]},
                {"id": "b", "title": "B", "depends_on": ["a"]},
            ],
        })
        self.assertEqual(status, 400)
        self.assertIn("cycle", invalid["error"])

    def test_theme_stylesheet_is_served_with_security_headers(self):
        status, body, headers = self.request("GET", "/assets/theme.css", token="")
        self.assertEqual(status, 200)
        self.assertIn(':root[data-accent="aurora"]', body)
        self.assertIn(':root[data-accent="ember"]', body)
        self.assertIn(':root[data-accent="jade"]', body)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")

if __name__ == "__main__":
    unittest.main()
