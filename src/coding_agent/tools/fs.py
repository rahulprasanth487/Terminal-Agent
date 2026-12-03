"""Workspace-sandboxed filesystem and search tools."""

from __future__ import annotations

import os
import re
from pathlib import Path

from coding_agent.tools.base import ToolDefinition

IGNORED_DIRS: frozenset[str] = frozenset(
    {".git",".env", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build"}
)
MAX_OUTPUT_CHARS = 24_000


def _resolve_safe_path(workdir: Path, rel_or_abs: str) -> Path:
    """Resolve a path and ensure it stays inside the active workspace."""
    candidate = (workdir / rel_or_abs).resolve()
    try:
        candidate.relative_to(workdir)
    except ValueError as exc:
        raise PermissionError(
            f"Access denied: '{rel_or_abs}' resolves outside workspace '{workdir}'."
        ) from exc
    return candidate


def create_fs_tools(workdir: Path) -> list[ToolDefinition]:
    """Create filesystem tools bound to the given workspace directory."""

    def read_file(path: str, start_line: int = 1, end_line: int | None = None) -> str:
        target = _resolve_safe_path(workdir, path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(1, int(start_line))
        end = len(lines) if end_line is None else min(len(lines), int(end_line))
        if start > end and lines:
            return f"(No lines in range {start}-{end}; file has {len(lines)} lines)"

        numbered = [
            f"{idx:4d} | {lines[idx - 1]}"
            for idx in range(start, end + 1)
        ]
        output = "\n".join(numbered) if numbered else "(empty file)"
        if len(output) > MAX_OUTPUT_CHARS:
            return output[:MAX_OUTPUT_CHARS] + "\n... [truncated]"
        return output

    def write_file(path: str, content: str) -> str:
        target = _resolve_safe_path(workdir, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        line_count = len(content.splitlines())
        return f"Wrote {line_count} lines to {target.relative_to(workdir)}."

    def edit_file(path: str, old_text: str, new_text: str) -> str:
        target = _resolve_safe_path(workdir, path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        original = target.read_text(encoding="utf-8")
        occurrences = original.count(old_text)
        if occurrences == 0:
            raise ValueError(f"Target text not found in {path}.")
        if occurrences > 1:
            raise ValueError(
                f"Target text matched {occurrences} times in {path}; provide a more specific snippet."
            )

        updated = original.replace(old_text, new_text, 1)
        target.write_text(updated, encoding="utf-8")
        return f"Updated {target.relative_to(workdir)}."

    def list_files(path: str = ".", pattern: str = "*") -> str:
        base = _resolve_safe_path(workdir, path)
        if not base.exists():
            raise FileNotFoundError(f"Directory not found: {path}")

        matches: list[str] = []
        for root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS)
            for fname in sorted(files):
                full_path = Path(root) / fname
                rel = full_path.relative_to(workdir).as_posix()
                if full_path.match(pattern) or Path(rel).match(pattern):
                    matches.append(rel)
                if len(matches) >= 200:
                    matches.append("... [truncated at 200 files]")
                    return "\n".join(matches)
        return "\n".join(matches) if matches else "(no matching files)"

    def grep_search(pattern: str, path: str = ".") -> str:
        base = _resolve_safe_path(workdir, path)
        if not base.exists():
            raise FileNotFoundError(f"Path not found: {path}")

        regex = re.compile(pattern)
        hits: list[str] = []

        files_to_scan: list[Path] = []
        if base.is_file():
            files_to_scan.append(base)
        else:
            for root, dirs, files in os.walk(base):
                dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS)
                for fname in sorted(files):
                    files_to_scan.append(Path(root) / fname)

        for file_path in files_to_scan:
            try:
                text = file_path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = file_path.relative_to(workdir).as_posix()
            for lineno, line in enumerate(text.splitlines(), start=1):
                if regex.search(line):
                    hits.append(f"{rel}:{lineno}: {line.strip()}")
                    if len(hits) >= 100:
                        hits.append("... [truncated at 100 matches]")
                        return "\n".join(hits)
        return "\n".join(hits) if hits else "(no matches found)"

    return [
        ToolDefinition(
            name="read_file",
            description="Read a file from the workspace with line numbers.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file."},
                    "start_line": {"type": "integer", "description": "1-based start line."},
                    "end_line": {"type": "integer", "description": "1-based end line (inclusive)."},
                },
                "required": ["path"],
            },
            handler=read_file,
        ),
        ToolDefinition(
            name="write_file",
            description="Create or overwrite a file in the workspace.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file."},
                    "content": {"type": "string", "description": "Full file content to write."},
                },
                "required": ["path", "content"],
            },
            handler=write_file,
        ),
        ToolDefinition(
            name="edit_file",
            description="Replace a unique exact text snippet in an existing file.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file."},
                    "old_text": {"type": "string", "description": "Exact existing text to replace."},
                    "new_text": {"type": "string", "description": "Replacement text."},
                },
                "required": ["path", "old_text", "new_text"],
            },
            handler=edit_file,
        ),
        ToolDefinition(
            name="list_files",
            description="List files in the workspace, optionally filtered by a glob pattern.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Subdirectory to list (default '.')."},
                    "pattern": {"type": "string", "description": "Glob pattern such as '*.py'."},
                },
            },
            handler=list_files,
        ),
        ToolDefinition(
            name="grep_search",
            description="Search for a regex pattern across files in the workspace.",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regular expression to search for."},
                    "path": {"type": "string", "description": "Subdirectory or file to search (default '.')."},
                },
                "required": ["pattern"],
            },
            handler=grep_search,
        ),
    ]
