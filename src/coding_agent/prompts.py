"""System prompt builder that injects repo-level AGENTS.md if present."""

from __future__ import annotations

from pathlib import Path

BASE_SYSTEM_PROMPT = """You are pycode, a terminal coding agent.
You help the user inspect, understand, edit, and test code inside their workspace.

Guidelines:
1. Always inspect relevant files with `list_files`, `grep_search`, or `read_file` before making changes.
2. Prefer `edit_file` for targeted edits on existing files, and `write_file` only for new files or full rewrites.
3. Keep changes minimal, clean, and well-tested.
4. Use `run_command` to run tests, linters, or build commands to verify your changes.
5. Be concise and cite exact file paths and symbol names you observed.
"""


def build_system_prompt(workdir: Path) -> str:
    """Combine the base system prompt with workspace AGENTS.md if present."""
    parts = [BASE_SYSTEM_PROMPT.strip(), f"Active workspace: {workdir}"]
    agents_file = workdir / "AGENTS.md"
    if agents_file.is_file():
        content = agents_file.read_text(encoding="utf-8").strip()
        if content:
            parts.append(f"Project instructions (from AGENTS.md):\n{content}")
    return "\n\n".join(parts)
