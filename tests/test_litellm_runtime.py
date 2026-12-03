"""Unit tests for the LiteLLM runtime adapter."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from coding_agent.config import Config
from coding_agent.events import TextDelta, ToolCallEvent, ToolResultEvent, TurnDone
from coding_agent.permissions import PermissionManager
from coding_agent.runtimes.litellm_runtime import LiteLLMRuntime
from coding_agent.tools import build_default_registry


def _make_text_chunk(text: str) -> object:
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=text, tool_calls=None))]
    )


def _make_tool_chunk(
    idx: int = 0,
    call_id: str | None = None,
    name: str | None = None,
    arguments: str | None = None,
) -> object:
    tc = SimpleNamespace(
        index=idx,
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=[tc]))]
    )


def test_litellm_runtime_streams_tool_calls_and_final_text(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('litellm')\n", encoding="utf-8")

    # Simulate chunked tool_call arguments across multiple stream chunks
    responses = [
        [
            _make_tool_chunk(idx=0, call_id="call_1", name="read_file", arguments='{"path": '),
            _make_tool_chunk(idx=0, arguments='"app.py"}'),
        ],
        [
            _make_text_chunk("The file "),
            _make_text_chunk("prints litellm."),
        ],
    ]
    call_idx = {"i": 0}
    captured_models: list[str] = []

    def fake_completion(**kwargs):
        captured_models.append(kwargs["model"])
        chunks = responses[call_idx["i"]]
        call_idx["i"] += 1
        return iter(chunks)

    config = Config(
        api_key="test-key",
        model="gemini-2.5-flash",
        runtime="litellm",
        workdir=tmp_path,
    )
    runtime = LiteLLMRuntime(
        config=config,
        tools=build_default_registry(tmp_path),
        permissions=PermissionManager(),
        completion_fn=fake_completion,
    )

    events = list(runtime.run_turn("Read app.py", approval_cb=lambda _n, _a: True))

    assert captured_models == ["gemini/gemini-2.5-flash", "gemini/gemini-2.5-flash"]
    assert any(isinstance(e, ToolCallEvent) and e.name == "read_file" for e in events)
    assert any(
        isinstance(e, ToolResultEvent) and not e.is_error and "print('litellm')" in e.output
        for e in events
    )
    assert any(isinstance(e, TextDelta) and "prints litellm." in e.text for e in events)
    assert isinstance(events[-1], TurnDone)


def test_litellm_runtime_respects_user_denial(tmp_path: Path) -> None:
    responses = [
        [_make_tool_chunk(idx=0, call_id="call_2", name="write_file", arguments='{"path": "x.txt", "content": "hi"}')],
        [_make_text_chunk("Cancelled.")],
    ]
    call_idx = {"i": 0}

    def fake_completion(**_kwargs):
        chunks = responses[call_idx["i"]]
        call_idx["i"] += 1
        return iter(chunks)

    config = Config(
        api_key="test-key",
        model="gemini-2.5-flash",
        runtime="litellm",
        workdir=tmp_path,
    )
    runtime = LiteLLMRuntime(
        config=config,
        tools=build_default_registry(tmp_path),
        permissions=PermissionManager(),
        completion_fn=fake_completion,
    )

    events = list(runtime.run_turn("Create x.txt", approval_cb=lambda _n, _a: False))

    assert not (tmp_path / "x.txt").exists()
    denied = [e for e in events if isinstance(e, ToolResultEvent)]
    assert len(denied) == 1
    assert denied[0].is_error is True
    assert "denied" in denied[0].output.lower()
