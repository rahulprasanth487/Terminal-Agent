"""Abstract runtime interface shared by SDK, ADK, LiteLLM, and LangGraph."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from typing import Any

from coding_agent.events import AgentEvent

ApprovalCallback = Callable[[str, dict[str, Any]], bool]


class BaseRuntime(ABC):
    """Contract that every coding-agent runtime backend must implement."""

    name: str = "base"

    @abstractmethod
    def run_turn(
        self,
        user_message: str,
        approval_cb: ApprovalCallback,
    ) -> Iterator[AgentEvent]:
        """Run one user turn (including any tool-calling loop) and yield AgentEvents."""

    @abstractmethod
    def reset(self) -> None:
        """Clear conversation history for a fresh session."""
