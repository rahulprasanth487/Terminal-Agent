"""Tool schema and registry shared across all agent runtimes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata and handler for a single agent tool."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., str]


class ToolRegistry:
    """Registry that stores tools and executes them safely by name."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register a tool definition."""
        self._tools[tool.name] = tool

    def list_tools(self) -> list[ToolDefinition]:
        """Return all registered tools in insertion order."""
        return list(self._tools.values())

    def get(self, name: str) -> ToolDefinition | None:
        """Look up a tool by name."""
        return self._tools.get(name)

    def execute(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        """Execute a registered tool and return (output, is_error)."""
        tool = self._tools.get(name)
        if tool is None:
            return f"Error: Unknown tool '{name}'.", True
        try:
            result = tool.handler(**args)
            return str(result), False
        except Exception as exc:  # noqa: BLE001
            return f"Error running {name}: {exc}", True
