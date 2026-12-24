"""Dependency-aware workflow plans with explicit, human-managed progress."""
from __future__ import annotations

import re
from typing import Any

from .storage import Store


class WorkflowError(ValueError):
    """A workflow definition or requested transition is invalid."""


class WorkflowEngine:
    MAX_STEPS = 16

    def __init__(self, store: Store) -> None:
        self.store = store

    def create(self, title: str, description: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
        normalized_title = self._text(title, "Workflow title", 100)
        normalized_description = self._text(description, "Workflow description", 2_000, allow_empty=True)
        normalized_steps = self._validate_steps(steps)
        return self.store.create_workflow(normalized_title, normalized_description, normalized_steps)

    def create_from_plan(self, objective: str, plan: list[str]) -> dict[str, Any]:
        normalized_objective = self._text(objective, "Objective", 2_000)
        if not isinstance(plan, list) or not 1 <= len(plan) <= self.MAX_STEPS:
            raise WorkflowError("A plan must contain between 1 and 16 steps")
        steps = []
        for index, description in enumerate(plan, start=1):
            title = f"Phase {index}: {description}"
            steps.append({
                "id": f"step-{index}",
                "title": title[:100],
                "description": description,
                "depends_on": [f"step-{index - 1}"] if index > 1 else [],
            })
        return self.create(normalized_objective[:100], normalized_objective, steps)

    def get(self, workflow_id: str) -> dict[str, Any] | None:
        return self.store.get_workflow(workflow_id)

    def list(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.store.list_workflows(limit)

    def transition(
        self, workflow_id: str, step_id: str, status: str, result: str = ""
    ) -> dict[str, Any]:
        if not isinstance(status, str) or status not in {"pending", "in_progress", "blocked", "completed"}:
            raise WorkflowError("Workflow status is invalid")
        if not isinstance(step_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", step_id):
            raise WorkflowError("Workflow step ID is invalid")
        if not isinstance(result, str):
            raise WorkflowError("Step result must be text")
        try:
            return self.store.transition_workflow_step(workflow_id, step_id, status, result)
        except ValueError as exc:
            raise WorkflowError(str(exc)) from exc

    @classmethod
    def _validate_steps(cls, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(steps, list) or not 1 <= len(steps) <= cls.MAX_STEPS:
            raise WorkflowError("A workflow must contain between 1 and 16 steps")
        normalized: list[dict[str, Any]] = []
        known: set[str] = set()
        for step in steps:
            if not isinstance(step, dict):
                raise WorkflowError("Each workflow step must be an object")
            step_id = step.get("id")
            if not isinstance(step_id, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}", step_id):
                raise WorkflowError("Each step requires a valid unique ID")
            if step_id in known:
                raise WorkflowError("Workflow step IDs must be unique")
            known.add(step_id)
            title = cls._text(step.get("title"), "Step title", 100)
            description = cls._text(step.get("description", ""), "Step description", 600, allow_empty=True)
            dependencies = step.get("depends_on", [])
            if not isinstance(dependencies, list) or len(dependencies) > cls.MAX_STEPS:
                raise WorkflowError("Step dependencies must be a list of at most 16 IDs")
            if any(not isinstance(item, str) for item in dependencies):
                raise WorkflowError("Step dependencies must contain text IDs")
            if len(set(dependencies)) != len(dependencies) or step_id in dependencies:
                raise WorkflowError("Step dependencies cannot be duplicated or self-referential")
            normalized.append({
                "id": step_id, "title": title, "description": description,
                "depends_on": dependencies,
            })
        for step in normalized:
            if any(dep not in known for dep in step["depends_on"]):
                raise WorkflowError(f"Step {step['id']} references an unknown dependency")
        cls._assert_acyclic(normalized)
        return normalized

    @staticmethod
    def _assert_acyclic(steps: list[dict[str, Any]]) -> None:
        dependencies = {step["id"]: set(step["depends_on"]) for step in steps}
        ready = [step_id for step_id, deps in dependencies.items() if not deps]
        visited = 0
        while ready:
            current = ready.pop()
            visited += 1
            for step_id, deps in dependencies.items():
                if current in deps:
                    deps.remove(current)
                    if not deps:
                        ready.append(step_id)
        if visited != len(dependencies):
            raise WorkflowError("Workflow dependencies contain a cycle")

    @staticmethod
    def _text(value: Any, label: str, maximum: int, allow_empty: bool = False) -> str:
        if not isinstance(value, str):
            raise WorkflowError(f"{label} must be text")
        normalized = value.strip()
        if (not normalized and not allow_empty) or len(normalized) > maximum:
            raise WorkflowError(f"{label} must contain {'0' if allow_empty else '1'} to {maximum} characters")
        return normalized
