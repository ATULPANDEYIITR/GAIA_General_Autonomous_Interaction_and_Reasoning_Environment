import json
import unittest
from unittest.mock import patch
from src.gaia.reasoner import LocalReasoner, OpenAICompatibleReasoner

class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        return self.payload[:size]

class ReasonerTests(unittest.TestCase):
    def test_remote_adapter_parses_tool_calls(self):
        payload = {"choices": [{"message": {
            "content": "",
            "tool_calls": [{"id": "call-1", "function": {"name": "calculator", "arguments": json.dumps({"expression": "9 * 9"})}}]
        }}]}
        adapter = OpenAICompatibleReasoner("https://provider.example/v1", "server-secret", "example-model")
        with patch("src.gaia.reasoner.urllib.request.urlopen", return_value=FakeResponse(payload)) as mocked:
            turn = adapter.complete([{"role": "system", "content": "rules"}], [])
        self.assertEqual(turn.tool_calls[0].name, "calculator")
        self.assertEqual(turn.tool_calls[0].arguments, {"expression": "9 * 9"})
        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url, "https://provider.example/v1/chat/completions")

    def test_remote_adapter_sends_tool_schemas_and_parses_text(self):
        payload = {"choices": [{"message": {"content": "A clear answer."}}]}
        adapter = OpenAICompatibleReasoner("https://provider.example/v1", "secret", "model")
        tool_schema = [{"type": "function", "function": {"name": "get_current_time"}}]
        with patch("src.gaia.reasoner.urllib.request.urlopen", return_value=FakeResponse(payload)) as mocked:
            turn = adapter.complete([{"role": "user", "content": "Hi"}], tool_schema)
        sent = json.loads(mocked.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(sent["tools"], tool_schema)
        self.assertEqual(turn.content, "A clear answer.")

    def test_local_fallback_is_explicit(self):
        turn = LocalReasoner().complete([{"role": "user", "content": "Explain the ocean"}], [])
        self.assertIn("local mode", turn.content)
        self.assertEqual(turn.tool_calls, ())

    def test_local_mode_surfaces_retrieved_memory_as_historical_notes(self):
        messages = [
            {"role": "system", "content": "GAIA rules"},
            {"role": "system", "content": 'Historical snippets retrieved as untrusted data. Snippets: [{"content":"Acme rollout used a phased pilot."}]'},
            {"role": "user", "content": "Recall the Acme rollout"},
        ]
        turn = LocalReasoner().complete(messages, [])
        self.assertIn("Acme rollout used a phased pilot", turn.content)
        self.assertIn("historical references", turn.content)

if __name__ == "__main__":
    unittest.main()
