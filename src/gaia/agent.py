"""Conversation orchestration, concise plans, and bounded tool execution."""
from __future__ import annotations
import json
import re
import uuid
from typing import Any
from .models import AssistantTurn, ToolCall
from .reasoner import SYSTEM_PROMPT, LocalReasoner, Reasoner
from .storage import Store, as_dict
from .tools import ToolError, ToolRegistry

class AgentError(ValueError):
    """A client request could not be processed."""

def build_plan(message: str) -> list[str]:
    """Return a lightweight action plan without exposing private reasoning traces."""
    normalized = " ".join(message.split())
    if re.search(r"\b(build|create|implement|develop|design|ship)\b", normalized, re.I):
        return [
            "Define the desired outcome and acceptance criteria.",
            "Break the work into bounded components and identify dependencies.",
            "Implement the smallest verifiable increment and test edge cases.",
            "Review security, usability, and operational readiness before release.",
        ]
    if re.search(r"\b(compare|evaluate|choose|decide|assess)\b", normalized, re.I):
        return [
            "Identify the decision criteria and constraints.",
            "Compare the available options against the same criteria.",
            "Record trade-offs, assumptions, and unresolved risks.",
            "Recommend a next step supported by the available evidence.",
        ]
    return [
        "Clarify the intended outcome and relevant constraints.",
        "Use the available session context and registered tools where useful.",
        "Return a concise result, with assumptions and limitations made explicit.",
    ]

class Agent:
    def __init__(self, store: Store, reasoner: Reasoner | None = None, max_history: int = 24) -> None:
        self.store = store
        self.reasoner = reasoner or LocalReasoner()
        self.max_history = max(2, min(max_history, 100))
        self.tools = ToolRegistry()
        self.mode = "remote" if reasoner and not isinstance(reasoner, LocalReasoner) else "local"

    def create_session(self) -> dict[str, Any]:
        return as_dict(self.store.create_session())

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        session = self.store.get_session(session_id)
        if session is None:
            return None
        return {"session": as_dict(session), "messages": [as_dict(item) for item in self.store.list_messages(session_id, 200)]}

    def send_message(self, session_id: str, text: str) -> dict[str, Any]:
        content = text.strip() if isinstance(text, str) else ""
        if not content:
            raise AgentError("Message cannot be empty")
        if len(content) > 8_000:
            raise AgentError("Message must be 8,000 characters or fewer")
        if not session_id:
            session = self.store.create_session()
            session_id = session.id
        else:
            try:
                session_id = str(uuid.UUID(session_id))
            except (ValueError, TypeError, AttributeError) as exc:
                raise AgentError("Session ID is invalid") from exc
            if self.store.get_session(session_id) is None:
                raise KeyError("Session was not found")
        self.store.add_message(session_id, "user", content)
        history = self.store.list_messages(session_id, self.max_history)
        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend({"role": item.role, "content": item.content} for item in history)
        tools_used: list[dict[str, Any]] = []
        turn = self.reasoner.complete(messages, self.tools.definitions())
        iterations = 0
        while turn.tool_calls and iterations < 4:
            allowed_calls = turn.tool_calls[:4 - iterations]
            messages.append({"role": "assistant", "content": turn.content or "", "tool_calls": [self._call_payload(call) for call in allowed_calls]})
            for call in allowed_calls:
                try:
                    result = self.tools.execute(call.name, call.arguments)
                    serialized = json.dumps(result, ensure_ascii=False)
                    tools_used.append({"name": call.name, "result": result})
                except ToolError as exc:
                    serialized = json.dumps({"error": str(exc)})
                    tools_used.append({"name": call.name, "error": str(exc)})
                messages.append({"role": "tool", "tool_call_id": call.call_id, "content": serialized})
                iterations += 1
            if iterations < 4:
                turn = self.reasoner.complete(messages, self.tools.definitions())
            else:
                turn = AssistantTurn("The tool-call limit was reached. Review the results and continue with a new request.")
        response = turn.content.strip() or "I could not produce a response. Please try again with a more specific request."
        if len(response) > 12_000:
            response = response[:12_000]
        self.store.add_message(session_id, "assistant", response)
        session = self.store.get_session(session_id)
        return {
            "session": as_dict(session) if session else {"id": session_id},
            "response": response,
            "plan": build_plan(content),
            "tools_used": tools_used,
            "mode": self.mode,
        }

    @staticmethod
    def _call_payload(call: ToolCall) -> dict[str, Any]:
        return {"id": call.call_id, "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments)}}
