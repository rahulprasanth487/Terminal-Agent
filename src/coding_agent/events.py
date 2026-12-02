"""Unified event stream emitted by all agent runtimes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TextDelta:
    """A streamed chunk of assistant text."""

    text: str


@dataclass(frozen=True)
class ToolCallEvent:
    """The model requested a tool execution."""

    id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True)
class ToolResultEvent:
    """Result returned after executing (or denying) a tool."""

    id: str
    name: str
    output: str
    is_error: bool = False


@dataclass(frozen=True)
class TurnDone:
    """The agent finished the current turn."""

    final_text: str = ""


@dataclass(frozen=True)
class ErrorEvent:
    """An error occurred during the agent turn."""

    message: str


AgentEvent = TextDelta | ToolCallEvent | ToolResultEvent | TurnDone | ErrorEvent
