"""Human-in-the-loop permission policy for tool execution."""

from __future__ import annotations

from dataclasses import dataclass, field

# Read-only tools run without prompting the user.
SAFE_TOOLS: frozenset[str] = frozenset({"read_file", "list_files", "grep_search"})


@dataclass
class PermissionManager:
    """Tracks which tools are auto-approved for the current session."""

    session_allowed: set[str] = field(default_factory=set)

    def is_auto_allowed(self, tool_name: str) -> bool:
        """Return True if the tool can run without asking the user."""
        return tool_name in SAFE_TOOLS or tool_name in self.session_allowed

    def allow_for_session(self, tool_name: str) -> None:
        """Remember approval for this tool for the rest of the session."""
        self.session_allowed.add(tool_name)
