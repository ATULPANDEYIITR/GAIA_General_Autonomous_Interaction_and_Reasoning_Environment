import tempfile
import unittest
from pathlib import Path
from main import build_agent
from src.gaia.config import Settings

class MainTests(unittest.TestCase):
    def test_builds_local_agent_and_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(database_path=Path(directory) / "main.sqlite3")
            agent = build_agent(settings)
            self.assertEqual(agent.mode, "local")
            self.assertEqual(agent.store.overview(), {"sessions": 0, "messages": 0, "workflows": 0})

if __name__ == "__main__":
    unittest.main()
