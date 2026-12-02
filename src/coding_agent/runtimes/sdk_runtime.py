"""Normal SDK runtime using the official google-genai client directly."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Any

from google import genai
from google.genai import types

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


def _to_genai_tool(registry: ToolRegistry) -> types.Tool:
    """Convert our ToolRegistry definitions into a Gemini Tool object."""
    declarations = [
        types.FunctionDeclaration(
            name=tool.name,
            description=tool.description,
            parameters_json_schema=tool.parameters,
        )
        for tool in registry.list_tools()
    ]
    return types.Tool(function_declarations=declarations)


class SdkRuntime(BaseRuntime):
    """Direct google-genai tool-calling loop (no agent framework)."""

    name = "sdk"

    def __init__(
        self,
        config: Config,
        tools: ToolRegistry,
        permissions: PermissionManager,
        client: Any | None = None,
    ) -> None:
        self.config = config
        self.tools = tools
        self.permissions = permissions
        self.client = client or genai.Client(api_key=config.api_key)
        self.system_prompt = build_system_prompt(config.workdir)
        self._genai_tool = _to_genai_tool(tools)
        self._history: list[types.Content] = []

    def reset(self) -> None:
        """Clear conversation history."""
        self._history.clear()

    def run_turn(
        self,
        user_message: str,
        approval_cb: ApprovalCallback,
    ) -> Iterator[AgentEvent]:
        """Execute the direct SDK ReAct / tool-calling loop."""
        self._history.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )

        gen_config = types.GenerateContentConfig(
            system_instruction=self.system_prompt,
            tools=[self._genai_tool],
        )

        for _step in range(self.config.max_steps):
            model_parts: list[types.Part] = []
            text_buffer: list[str] = []
            function_calls: list[types.FunctionCall] = []

            try:
                stream = self.client.models.generate_content_stream(
                    model=self.config.model,
                    contents=self._history,
                    config=gen_config,
                )
                for chunk in stream:
                    candidates = getattr(chunk, "candidates", None) or []
                    if not candidates or not candidates[0].content:
                        continue
                    for part in candidates[0].content.parts or []:
                        model_parts.append(part)
                        if getattr(part, "text", None) and not getattr(part, "thought", False):
                            text_buffer.append(part.text)
                            yield TextDelta(text=part.text)
                        if getattr(part, "function_call", None):
                            function_calls.append(part.function_call)
            except Exception as exc:  # noqa: BLE001
                yield ErrorEvent(message=f"Gemini API error: {exc}")
                return

            if model_parts:
                self._history.append(types.Content(role="model", parts=model_parts))

            if not function_calls:
                yield TurnDone(final_text="".join(text_buffer))
                return

            response_parts: list[types.Part] = []
            for fc in function_calls:
                call_id = getattr(fc, "id", None) or str(uuid.uuid4())[:8]
                tool_name = fc.name or ""
                tool_args = dict(fc.args or {})

                yield ToolCallEvent(id=call_id, name=tool_name, args=tool_args)

                if self.permissions.is_auto_allowed(tool_name) or approval_cb(tool_name, tool_args):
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

                response_parts.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response={"result": output, "is_error": is_error},
                    )
                )

            self._history.append(types.Content(role="user", parts=response_parts))

        yield ErrorEvent(
            message=f"Stopped after reaching max_steps ({self.config.max_steps})."
        )
