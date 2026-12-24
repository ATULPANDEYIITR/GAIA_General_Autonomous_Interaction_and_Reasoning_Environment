"""Small, typed domain objects shared across GAIA components."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]

@dataclass(frozen=True, slots=True)
class AssistantTurn:
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)

@dataclass(frozen=True, slots=True)
class Session:
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0

@dataclass(frozen=True, slots=True)
class Message:
    id: int
    session_id: str
    role: str
    content: str
    created_at: str
