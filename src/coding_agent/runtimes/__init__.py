"""Runtime factory for selecting between sdk, adk, litellm, and langgraph."""

from __future__ import annotations

from coding_agent.config import Config
from coding_agent.permissions import PermissionManager
from coding_agent.runtimes.base import BaseRuntime
from coding_agent.runtimes.sdk_runtime import SdkRuntime
from coding_agent.tools import ToolRegistry

SUPPORTED_RUNTIMES = ("sdk", "adk", "litellm", "langgraph")


def create_runtime(
    config: Config,
    tools: ToolRegistry,
    permissions: PermissionManager,
) -> BaseRuntime:
    """Instantiate the requested agent runtime."""
    if config.runtime == "sdk":
        return SdkRuntime(config=config, tools=tools, permissions=permissions)
    if config.runtime in {"adk", "litellm", "langgraph"}:
        raise NotImplementedError(
            f"Runtime '{config.runtime}' is planned for a later phase. Use '--runtime sdk' for now."
        )
    raise ValueError(
        f"Unknown runtime '{config.runtime}'. Choose from: {', '.join(SUPPORTED_RUNTIMES)}"
    )


__all__ = ["BaseRuntime", "SdkRuntime", "SUPPORTED_RUNTIMES", "create_runtime"]
