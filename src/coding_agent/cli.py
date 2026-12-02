"""CLI entry point for pycode."""

from __future__ import annotations

import argparse
import sys

from rich.console import Console

from coding_agent.config import Config
from coding_agent.permissions import PermissionManager
from coding_agent.runtimes import SUPPORTED_RUNTIMES, create_runtime
from coding_agent.tools import build_default_registry
from coding_agent.ui import TerminalUI


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI flags."""
    parser = argparse.ArgumentParser(
        prog="pycode",
        description="A Claude Code-style terminal coding agent with pluggable runtimes.",
    )
    parser.add_argument(
        "--runtime",
        choices=SUPPORTED_RUNTIMES,
        default="sdk",
        help="Agent runtime backend (default: sdk).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Gemini model name (default: PYCODE_MODEL or gemini-2.5-flash).",
    )
    parser.add_argument(
        "--workdir",
        default=".",
        help="Target workspace directory (default: current directory).",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=20,
        help="Maximum tool-calling iterations per turn (default: 20).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Launch the pycode terminal coding agent."""
    args = parse_args(argv)
    console = Console()

    try:
        config = Config.from_env(
            runtime=args.runtime,
            model=args.model,
            workdir=args.workdir,
            max_steps=args.max_steps,
        )
        tools = build_default_registry(config.workdir)
        permissions = PermissionManager()
        runtime = create_runtime(config=config, tools=tools, permissions=permissions)
    except (ValueError, NotImplementedError) as exc:
        console.print(f"[bold red]Startup error:[/bold red] {exc}")
        return 1

    ui = TerminalUI(config=config, runtime=runtime, permissions=permissions, console=console)
    ui.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
