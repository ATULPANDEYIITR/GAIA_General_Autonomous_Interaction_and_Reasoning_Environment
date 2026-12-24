import tempfile
import unittest
from pathlib import Path
from src.gaia.agent import Agent, AgentError, build_plan
from src.gaia.reasoner import LocalReasoner
from src.gaia.storage import Store

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp_dir.name) / "agent.sqlite3")
        self.agent = Agent(self.store, LocalReasoner(), max_history=6)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_calculation_uses_allowlisted_tool_and_persists_result(self):
        session = self.agent.create_session()
        result = self.agent.send_message(session["id"], "Calculate 12 * (3 + 2).")
        self.assertIn("60", result["response"])
        self.assertEqual(result["mode"], "local")
        self.assertEqual(result["tools_used"][0]["name"], "calculator")
        history = self.agent.get_session(session["id"])["messages"]
        self.assertEqual([message["role"] for message in history], ["user", "assistant"])

    def test_creates_a_session_when_id_is_empty(self):
        result = self.agent.send_message("", "What time is it?")
        self.assertEqual(result["tools_used"][0]["name"], "get_current_time")
        self.assertTrue(result["session"]["id"])

    def test_validates_messages_and_unknown_sessions(self):
        with self.assertRaises(AgentError):
            self.agent.send_message("", "   ")
        with self.assertRaises(AgentError):
            self.agent.send_message("not-a-uuid", "hello")
        with self.assertRaises(KeyError):
            self.agent.send_message("b4a6aa93-efb0-49ee-80d9-e08cf0ff3091", "hello")

    def test_plan_is_actionable_and_bounded(self):
        plan = build_plan("Build and ship a customer portal")
        self.assertGreaterEqual(len(plan), 3)
        self.assertLessEqual(len(plan), 5)
        self.assertIn("acceptance criteria", plan[0])

if __name__ == "__main__":
    unittest.main()
