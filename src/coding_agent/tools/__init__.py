"""Tool registry builder for pycode."""

from __future__ import annotations

from pathlib import Path

from coding_agent.tools.base import ToolDefinition, ToolRegistry
from coding_agent.tools.fs import create_fs_tools
from coding_agent.tools.shell import create_shell_tools


def build_default_registry(workdir: Path) -> ToolRegistry:
    """Create a ToolRegistry populated with all core file and shell tools."""
    registry = ToolRegistry()
    for tool in [*create_fs_tools(workdir), *create_shell_tools(workdir)]:
        registry.register(tool)
    return registry


__all__ = ["ToolDefinition", "ToolRegistry", "build_default_registry"]
