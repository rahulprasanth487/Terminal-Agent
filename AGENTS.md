# AGENTS.md

## Project Overview
`pycode` is a Claude Code-style terminal coding agent built in Python 3.11+ using Google AI Studio (`GEMINI_API_KEY`).
It decouples the Terminal UI and Tool Engine from the LLM backend via a pluggable runtime interface (`sdk`, `adk`, `litellm`, `langgraph`).

## Tech Stack
- **Language:** Python 3.11+
- **Terminal UI:** `rich` + `prompt_toolkit`
- **Runtimes:** `google-genai` (Phase 1), `google-adk`, `litellm`, `langgraph`
- **Testing:** `pytest`

## Commands
- Install (editable + dev): `pip install -e ".[dev]"`
- Run agent: `pycode --runtime sdk`
- Run tests: `pytest`

## Architecture & Rules
1. **Unified Event Stream (`events.py`):** Every runtime must yield the same `AgentEvent` types (`TextDelta`, `ToolCallEvent`, `ToolResultEvent`, `TurnDone`, `ErrorEvent`). Never put UI formatting inside a runtime.
2. **Workspace Sandboxing (`tools/`):** All file tools (`read_file`, `write_file`, `edit_file`, `list_files`, `grep_search`) must resolve paths relative to the active workspace and reject any path escaping it.
3. **Human-in-the-Loop (`permissions.py`):** Read-only tools are auto-approved; mutating tools (`write_file`, `edit_file`) and `run_command` must request user confirmation before executing.
4. **No Hardcoded Secrets:** Always load `GEMINI_API_KEY` from environment / `.env`.
