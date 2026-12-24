import tempfile
import unittest
from pathlib import Path
from src.gaia.storage import Store
from src.gaia.workflow import WorkflowEngine, WorkflowError

class WorkflowEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp_dir.name) / "workflow.sqlite3")
        self.engine = WorkflowEngine(self.store)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_creates_dependency_graph_and_enforces_progress(self):
        workflow = self.engine.create("Release a service", "Controlled delivery", [
            {"id": "design", "title": "Design", "description": "Define architecture", "depends_on": []},
            {"id": "build", "title": "Build", "description": "Implement components", "depends_on": ["design"]},
            {"id": "verify", "title": "Verify", "description": "Run checks", "depends_on": ["build"]},
        ])
        self.assertEqual(workflow["status"], "pending")
        with self.assertRaises(WorkflowError):
            self.engine.transition(workflow["id"], "build", "in_progress")
        workflow = self.engine.transition(workflow["id"], "design", "in_progress")
        self.assertEqual(workflow["status"], "in_progress")
        workflow = self.engine.transition(workflow["id"], "design", "completed", "Design reviewed")
        with self.assertRaises(WorkflowError):
            self.engine.transition(workflow["id"], "verify", "in_progress")
        workflow = self.engine.transition(workflow["id"], "build", "in_progress")
        workflow = self.engine.transition(workflow["id"], "build", "completed")
        workflow = self.engine.transition(workflow["id"], "verify", "in_progress")
        workflow = self.engine.transition(workflow["id"], "verify", "completed")
        self.assertEqual(workflow["status"], "completed")
        self.assertEqual(workflow["steps"][-1]["status"], "completed")

    def test_rejects_cycles_unknown_dependencies_and_duplicate_ids(self):
        with self.assertRaises(WorkflowError):
            self.engine.create("Cycle", "", [
                {"id": "a", "title": "A", "depends_on": ["b"]},
                {"id": "b", "title": "B", "depends_on": ["a"]},
            ])
        with self.assertRaises(WorkflowError):
            self.engine.create("Unknown", "", [
                {"id": "a", "title": "A", "depends_on": ["missing"]},
            ])
        with self.assertRaises(WorkflowError):
            self.engine.create("Duplicate", "", [
                {"id": "a", "title": "A"},
                {"id": "a", "title": "Again"},
            ])

    def test_caps_steps_and_validates_fields(self):
        too_many = [{"id": f"s{i}", "title": f"Step {i}"} for i in range(17)]
        with self.assertRaises(WorkflowError):
            self.engine.create("Too many", "", too_many)
        with self.assertRaises(WorkflowError):
            self.engine.create("Bad", "", [{"id": "../bad", "title": "Bad"}])
        with self.assertRaises(WorkflowError):
            self.engine.create("Bad title", "", [{"id": "s1", "title": ""}])

    def test_plan_creation_is_linear_and_audited(self):
        workflow = self.engine.create_from_plan(
            "Prepare the launch",
            ["Confirm scope", "Build increment", "Verify release"],
        )
        self.assertEqual(workflow["steps"][1]["depends_on"], ["step-1"])
        events = self.store.list_audit_events(5)
        self.assertEqual(events[0]["event_type"], "workflow.created")

    def test_blocks_illegal_transitions_and_allows_unblocking(self):
        workflow = self.engine.create("Review", "", [{"id": "s1", "title": "Review"}])
        with self.assertRaises(WorkflowError):
            self.engine.transition(workflow["id"], "s1", "completed")
        workflow = self.engine.transition(workflow["id"], "s1", "blocked")
        self.assertEqual(workflow["status"], "blocked")
        workflow = self.engine.transition(workflow["id"], "s1", "pending")
        self.assertEqual(workflow["status"], "pending")
        with self.assertRaises(WorkflowError):
            self.engine.transition(workflow["id"], "s1", "unknown")

if __name__ == "__main__":
    unittest.main()
