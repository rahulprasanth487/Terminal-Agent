# pycode — Terminal Coding Agent

A Claude Code / Pi-style terminal coding agent built in Python, powered by **Google AI Studio (`GEMINI_API_KEY`)**, with a pluggable runtime architecture.

## Architecture

- **Terminal UI (`Rich` + `prompt_toolkit`)**: Streaming markdown, tool-call panels, unified diff previews, and `[y/n/always]` approval prompts.
- **Core Tools**: Workspace-sandboxed `read_file`, `write_file`, `edit_file`, `list_files`, `grep_search`, and `run_command`.
- **Pluggable Runtimes**:
  - `sdk` *(Phase 1)*: Direct `google-genai` SDK tool-calling loop.
  - `adk` *(Planned)*: Google ADK `Agent` + `Runner`.
  - `litellm` *(Planned)*: LiteLLM unified completion API.
  - `langgraph` *(Planned)*: LangGraph `StateGraph` agent.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` and set your `GEMINI_API_KEY` from Google AI Studio:

```powershell
copy .env.example .env
```

## Usage

```powershell
pycode
# or with options:
pycode --runtime sdk --model gemini-2.5-flash --workdir .
```

## Tests

```powershell
pytest
```
