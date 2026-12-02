"""Unit tests for the Normal SDK (google-genai) runtime loop."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from google.genai import types

from coding_agent.config import Config
from coding_agent.events import TextDelta, ToolCallEvent, ToolResultEvent, TurnDone
from coding_agent.permissions import PermissionManager
from coding_agent.runtimes.sdk_runtime import SdkRuntime
from coding_agent.tools import build_default_registry


class _FakeModels:
    def __init__(self, responses: list[list[object]]) -> None:
        self._responses = responses
        self._idx = 0

    def generate_content_stream(self, **_kwargs):
        chunks = self._responses[self._idx]
        self._idx += 1
        return iter(chunks)


def _make_chunk(*parts: types.Part) -> object:
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=list(parts)))]
    )


def test_sdk_runtime_tool_call_and_final_text(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")

    fc = types.FunctionCall(id="call-1", name="read_file", args={"path": "app.py"})
    fake_client = SimpleNamespace(
        models=_FakeModels(
            responses=[
                [_make_chunk(types.Part(function_call=fc))],
                [_make_chunk(types.Part(text="The file prints hi."))],
            ]
        )
    )

    config = Config(api_key="test-key", model="gemini-2.5-flash", workdir=tmp_path)
    runtime = SdkRuntime(
        config=config,
        tools=build_default_registry(tmp_path),
        permissions=PermissionManager(),
        client=fake_client,
    )

    events = list(runtime.run_turn("What does app.py do?", approval_cb=lambda _n, _a: True))

    assert any(isinstance(e, ToolCallEvent) and e.name == "read_file" for e in events)
    assert any(
        isinstance(e, ToolResultEvent) and not e.is_error and "print('hi')" in e.output
        for e in events
    )
    assert any(isinstance(e, TextDelta) and "prints hi" in e.text for e in events)
    assert isinstance(events[-1], TurnDone)


def test_sdk_runtime_respects_user_denial(tmp_path: Path) -> None:
    fc = types.FunctionCall(
        id="call-2",
        name="write_file",
        args={"path": "danger.txt", "content": "nope"},
    )
    fake_client = SimpleNamespace(
        models=_FakeModels(
            responses=[
                [_make_chunk(types.Part(function_call=fc))],
                [_make_chunk(types.Part(text="Understood, I did not write the file."))],
            ]
        )
    )

    config = Config(api_key="test-key", model="gemini-2.5-flash", workdir=tmp_path)
    runtime = SdkRuntime(
        config=config,
        tools=build_default_registry(tmp_path),
        permissions=PermissionManager(),
        client=fake_client,
    )

    events = list(runtime.run_turn("Create danger.txt", approval_cb=lambda _n, _a: False))

    assert not (tmp_path / "danger.txt").exists()
    denied_results = [e for e in events if isinstance(e, ToolResultEvent)]
    assert len(denied_results) == 1
    assert denied_results[0].is_error is True
    assert "denied" in denied_results[0].output.lower()
