"""LiteLLM runtime using OpenAI-compatible multi-provider completion API."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator
from typing import Any

from coding_agent.config import Config
from coding_agent.events import (
    AgentEvent,
    ErrorEvent,
    TextDelta,
    ToolCallEvent,
    ToolResultEvent,
    TurnDone,
)
from coding_agent.permissions import PermissionManager
from coding_agent.prompts import build_system_prompt
from coding_agent.runtimes.base import ApprovalCallback, BaseRuntime
from coding_agent.tools import ToolRegistry


def _to_openai_tools(registry: ToolRegistry) -> list[dict[str, Any]]:
    """Convert ToolRegistry definitions to OpenAI-compatible function schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }
        for tool in registry.list_tools()
    ]


def _resolve_litellm_model(model: str) -> str:
    """Prefix bare Gemini model names with 'gemini/' for LiteLLM."""
    if "/" in model:
        return model
    return f"gemini/{model}"


class LiteLLMRuntime(BaseRuntime):
    """Tool-calling agent loop powered by litellm.completion(..., stream=True)."""

    name = "litellm"

    def __init__(
        self,
        config: Config,
        tools: ToolRegistry,
        permissions: PermissionManager,
        completion_fn: Callable[..., Any] | None = None,
    ) -> None:
        self.config = config
        self.tools = tools
        self.permissions = permissions
        if completion_fn is not None:
            self._completion = completion_fn
        else:
            import litellm

            self._completion = litellm.completion

        self.system_prompt = build_system_prompt(config.workdir)
        self._litellm_model = _resolve_litellm_model(config.model)
        self._openai_tools = _to_openai_tools(tools)
        self._messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt}
        ]

    def reset(self) -> None:
        """Clear conversation history while keeping the system prompt."""
        self._messages = [{"role": "system", "content": self.system_prompt}]

    def run_turn(
        self,
        user_message: str,
        approval_cb: ApprovalCallback,
    ) -> Iterator[AgentEvent]:
        """Execute the streaming tool-calling loop via LiteLLM."""
        self._messages.append({"role": "user", "content": user_message})

        for _step in range(self.config.max_steps):
            text_buffer: list[str] = []
            tool_call_buffers: dict[int, dict[str, str]] = {}

            try:
                stream = self._completion(
                    model=self._litellm_model,
                    messages=self._messages,
                    tools=self._openai_tools,
                    stream=True,
                    api_key=self.config.api_key,
                )
                for chunk in stream:
                    choices = getattr(chunk, "choices", None) or []
                    if not choices:
                        continue
                    delta = getattr(choices[0], "delta", None)
                    if delta is None:
                        continue

                    content = getattr(delta, "content", None)
                    if content:
                        text_buffer.append(content)
                        yield TextDelta(text=content)

                    delta_tool_calls = getattr(delta, "tool_calls", None) or []
                    for tc in delta_tool_calls:
                        idx = getattr(tc, "index", 0) or 0
                        buf = tool_call_buffers.setdefault(
                            idx,
                            {"id": "", "name": "", "arguments": ""},
                        )
                        tc_id = getattr(tc, "id", None)
                        if tc_id:
                            buf["id"] = tc_id
                        fn = getattr(tc, "function", None)
                        if fn is not None:
                            fn_name = getattr(fn, "name", None)
                            if fn_name:
                                buf["name"] += fn_name
                            fn_args = getattr(fn, "arguments", None)
                            if fn_args:
                                buf["arguments"] += fn_args
            except Exception as exc:  # noqa: BLE001
                yield ErrorEvent(message=f"LiteLLM error: {exc}")
                return

            full_text = "".join(text_buffer)
            if not tool_call_buffers:
                self._messages.append({"role": "assistant", "content": full_text})
                yield TurnDone(final_text=full_text)
                return

            ordered_calls = [
                tool_call_buffers[idx] for idx in sorted(tool_call_buffers)
            ]
            assistant_tool_calls = []
            for tc_buf in ordered_calls:
                if not tc_buf["id"]:
                    tc_buf["id"] = f"call_{uuid.uuid4().hex[:8]}"
                assistant_tool_calls.append(
                    {
                        "id": tc_buf["id"],
                        "type": "function",
                        "function": {
                            "name": tc_buf["name"],
                            "arguments": tc_buf["arguments"] or "{}",
                        },
                    }
                )

            self._messages.append(
                {
                    "role": "assistant",
                    "content": full_text or None,
                    "tool_calls": assistant_tool_calls,
                }
            )

            for tc_buf in ordered_calls:
                call_id = tc_buf["id"]
                tool_name = tc_buf["name"]
                raw_args = tc_buf["arguments"] or "{}"

                try:
                    tool_args = json.loads(raw_args)
                    if not isinstance(tool_args, dict):
                        raise ValueError("Tool arguments must be a JSON object.")
                except Exception as exc:  # noqa: BLE001
                    tool_args = {}
                    yield ToolCallEvent(id=call_id, name=tool_name, args=tool_args)
                    err_msg = f"Invalid JSON arguments for '{tool_name}': {exc}"
                    yield ToolResultEvent(
                        id=call_id, name=tool_name, output=err_msg, is_error=True
                    )
                    self._messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call_id,
                            "name": tool_name,
                            "content": err_msg,
                        }
                    )
                    continue

                yield ToolCallEvent(id=call_id, name=tool_name, args=tool_args)

                if self.permissions.is_auto_allowed(tool_name) or approval_cb(
                    tool_name, tool_args
                ):
                    output, is_error = self.tools.execute(tool_name, tool_args)
                else:
                    output = f"User denied execution of '{tool_name}'."
                    is_error = True

                yield ToolResultEvent(
                    id=call_id,
                    name=tool_name,
                    output=output,
                    is_error=is_error,
                )

                self._messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "name": tool_name,
                        "content": output,
                    }
                )

        yield ErrorEvent(
            message=f"Stopped after reaching max_steps ({self.config.max_steps})."
        )
