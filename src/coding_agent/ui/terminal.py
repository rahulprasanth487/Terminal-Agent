"""Claude Code-style terminal UI using Rich and prompt_toolkit."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.text import Text

from coding_agent.config import Config
from coding_agent.events import (
    ErrorEvent,
    TextDelta,
    ToolCallEvent,
    ToolResultEvent,
    TurnDone,
)
from coding_agent.permissions import PermissionManager
from coding_agent.runtimes.base import BaseRuntime

SLASH_COMMANDS = ["/help", "/clear", "/model", "/runtime", "/exit", "/quit"]


class TerminalUI:
    """Interactive REPL that renders streamed events and tool approvals."""

    def __init__(
        self,
        config: Config,
        runtime: BaseRuntime,
        permissions: PermissionManager,
        console: Console | None = None,
    ) -> None:
        self.config = config
        self.runtime = runtime
        self.permissions = permissions
        self.console = console or Console()
        history_path = Path.home() / ".pycode_history"
        self.session: PromptSession[str] = PromptSession(
            history=FileHistory(str(history_path)),
            completer=WordCompleter(SLASH_COMMANDS, ignore_case=True),
        )

    def print_banner(self) -> None:
        """Display startup banner with runtime, model, and workspace."""
        info = Text()
        info.append("pycode", style="bold cyan")
        info.append("  |  runtime: ")
        info.append(self.runtime.name, style="bold green")
        info.append("  |  model: ")
        info.append(self.config.model, style="bold yellow")
        info.append(f"\nworkspace: {self.config.workdir}", style="dim")
        info.append("\nType a coding task or /help for commands.", style="dim")
        self.console.print(Panel(info, border_style="cyan", padding=(0, 1)))

    def _format_tool_label(self, name: str, args: dict[str, Any]) -> str:
        """Create a compact Claude Code-style tool label."""
        if name == "read_file":
            return f"Read({args.get('path', '')})"
        if name == "write_file":
            return f"Write({args.get('path', '')})"
        if name == "edit_file":
            return f"Edit({args.get('path', '')})"
        if name == "list_files":
            return f"List({args.get('path', '.')})"
        if name == "grep_search":
            return f"Grep({args.get('pattern', '')})"
        if name == "run_command":
            return f"Bash({args.get('command', '')})"
        return f"{name}({args})"

    def _print_diff_panel(self, old_text: str, new_text: str, rel_path: str, title: str) -> None:
        """Render a red/green unified diff inside a Rich panel."""
        diff_lines = list(
            difflib.unified_diff(
                old_text.splitlines(),
                new_text.splitlines(),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
                lineterm="",
            )
        )
        diff = "\n".join(diff_lines) if diff_lines else "(no changes)"
        if len(diff) > 3000:
            diff = diff[:3000] + "\n... [diff truncated]"
        self.console.print(
            Panel(
                Syntax(diff, "diff", theme="monokai"),
                title=title,
                border_style="yellow",
            )
        )

    def _render_approval_preview(self, name: str, args: dict[str, Any]) -> None:
        """Show a diff or command preview before asking for confirmation."""
        if name == "edit_file":
            rel_path = str(args.get("path", ""))
            self._print_diff_panel(
                str(args.get("old_text", "")),
                str(args.get("new_text", "")),
                rel_path,
                title=f"Proposed Edit: {rel_path}",
            )
        elif name == "write_file":
            rel_path = str(args.get("path", ""))
            new_content = str(args.get("content", ""))
            target = (self.config.workdir / rel_path).resolve()
            old_content = ""
            if target.is_file():
                try:
                    target.relative_to(self.config.workdir)
                    old_content = target.read_text(encoding="utf-8", errors="replace")
                except (ValueError, OSError):
                    old_content = ""
            self._print_diff_panel(
                old_content,
                new_content,
                rel_path,
                title=f"Proposed Write: {rel_path}",
            )
        elif name == "run_command":
            self.console.print(
                Panel(
                    f"$ {args.get('command', '')}",
                    title="Proposed Command",
                    border_style="yellow",
                )
            )

    def ask_approval(self, name: str, args: dict[str, Any]) -> bool:
        """Prompt the user to approve or deny a mutating/shell tool."""
        self._render_approval_preview(name, args)
        while True:
            answer = (
                self.console.input(
                    f"[bold yellow]Allow {name}?[/bold yellow] [dim]\\[y]es / \\[n]o / \\[a]lways:[/dim] "
                )
                .strip()
                .lower()
            )
            if answer in {"y", "yes"}:
                return True
            if answer in {"a", "always"}:
                self.permissions.allow_for_session(name)
                return True
            if answer in {"n", "no", ""}:
                return False
            self.console.print("[dim]Please enter y, n, or a.[/dim]")

    def _handle_slash_command(self, line: str) -> bool:
        """Handle local slash commands. Return False if the REPL should exit."""
        cmd = line.strip().split()[0].lower()
        if cmd in {"/exit", "/quit"}:
            self.console.print("[dim]Goodbye.[/dim]")
            return False
        if cmd == "/clear":
            self.runtime.reset()
            self.console.print("[dim]Conversation history cleared.[/dim]")
            return True
        if cmd == "/model":
            self.console.print(f"[dim]Current model: {self.config.model}[/dim]")
            return True
        if cmd == "/runtime":
            self.console.print(f"[dim]Current runtime: {self.runtime.name}[/dim]")
            return True
        if cmd == "/help":
            self.console.print(
                Panel(
                    "/help     Show commands\n"
                    "/clear    Reset conversation history\n"
                    "/model    Show active model\n"
                    "/runtime  Show active runtime\n"
                    "/exit     Quit pycode",
                    title="Commands",
                    border_style="dim",
                )
            )
            return True
        self.console.print(f"[red]Unknown command: {cmd}[/red]")
        return True

    def _run_turn_with_ui(self, user_input: str) -> None:
        """Stream events from the runtime and render them cleanly."""
        text_chunks: list[str] = []
        live: Live | None = None

        def stop_live() -> None:
            nonlocal live
            if live is not None:
                live.stop()
                live = None

        for event in self.runtime.run_turn(user_input, self.ask_approval):
            if isinstance(event, TextDelta):
                text_chunks.append(event.text)
                if live is None:
                    live = Live(
                        Markdown("".join(text_chunks)),
                        console=self.console,
                        refresh_per_second=12,
                    )
                    live.start()
                else:
                    live.update(Markdown("".join(text_chunks)))

            elif isinstance(event, ToolCallEvent):
                stop_live()
                text_chunks.clear()
                label = self._format_tool_label(event.name, event.args)
                self.console.print(f"[bold blue]● {label}[/bold blue]")

            elif isinstance(event, ToolResultEvent):
                first_line = event.output.splitlines()[0] if event.output else "(empty)"
                if len(first_line) > 100:
                    first_line = first_line[:100] + "..."
                style = "red" if event.is_error else "dim"
                self.console.print(f"  [dim]└─[/dim] [{style}]{first_line}[/{style}]")

            elif isinstance(event, TurnDone):
                stop_live()
                self.console.print()

            elif isinstance(event, ErrorEvent):
                stop_live()
                self.console.print(f"[bold red]Error:[/bold red] {event.message}\n")

    def run(self) -> None:
        """Start the interactive terminal loop."""
        self.print_banner()
        while True:
            try:
                user_input = self.session.prompt("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                self.console.print("\n[dim]Goodbye.[/dim]")
                break

            if not user_input:
                continue

            if user_input.startswith("/"):
                if not self._handle_slash_command(user_input):
                    break
                continue

            self._run_turn_with_ui(user_input)
