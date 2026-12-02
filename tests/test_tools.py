"""Unit tests for workspace-sandboxed file and shell tools."""

from __future__ import annotations

from pathlib import Path

from coding_agent.tools import build_default_registry


def test_write_read_edit_list_grep(tmp_path: Path) -> None:
    registry = build_default_registry(tmp_path)

    out, err = registry.execute("write_file", {"path": "hello.py", "content": "x = 1\ny = 2\n"})
    assert not err
    assert "Wrote 2 lines" in out

    out, err = registry.execute("read_file", {"path": "hello.py"})
    assert not err
    assert "1 | x = 1" in out
    assert "2 | y = 2" in out

    out, err = registry.execute(
        "edit_file",
        {"path": "hello.py", "old_text": "y = 2", "new_text": "y = 42"},
    )
    assert not err
    assert (tmp_path / "hello.py").read_text(encoding="utf-8") == "x = 1\ny = 42\n"

    out, err = registry.execute("list_files", {"pattern": "*.py"})
    assert not err
    assert "hello.py" in out

    out, err = registry.execute("grep_search", {"pattern": "42"})
    assert not err
    assert "hello.py:2: y = 42" in out


def test_workspace_sandboxing_blocks_escape(tmp_path: Path) -> None:
    registry = build_default_registry(tmp_path)
    out, err = registry.execute("read_file", {"path": "../secret.txt"})
    assert err
    assert "outside workspace" in out


def test_run_command_executes_in_workdir(tmp_path: Path) -> None:
    registry = build_default_registry(tmp_path)
    out, err = registry.execute("run_command", {"command": "python -c \"print('ok')\""})
    assert not err
    assert "Exit code: 0" in out
    assert "ok" in out
