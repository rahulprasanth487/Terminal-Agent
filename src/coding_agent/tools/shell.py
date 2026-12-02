"""Workspace-scoped shell execution tool."""

from __future__ import annotations

import subprocess
from pathlib import Path

from coding_agent.tools.base import ToolDefinition

MAX_SHELL_OUTPUT = 16_000


def create_shell_tools(workdir: Path) -> list[ToolDefinition]:
    """Create shell execution tools bound to the workspace directory."""

    def run_command(command: str, timeout: int = 30) -> str:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=workdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1, int(timeout)),
        )
        parts = [f"Exit code: {completed.returncode}"]
        if completed.stdout.strip():
            parts.append(f"STDOUT:\n{completed.stdout.strip()}")
        if completed.stderr.strip():
            parts.append(f"STDERR:\n{completed.stderr.strip()}")
        output = "\n\n".join(parts)
        if len(output) > MAX_SHELL_OUTPUT:
            return output[:MAX_SHELL_OUTPUT] + "\n... [truncated]"
        return output

    return [
        ToolDefinition(
            name="run_command",
            description="Run a shell command inside the workspace directory.",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute."},
                    "timeout": {"type": "integer", "description": "Timeout in seconds (default 30)."},
                },
                "required": ["command"],
            },
            handler=run_command,
        )
    ]
