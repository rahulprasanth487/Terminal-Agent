# pycode — Terminal Coding Agent
<img width="1905" height="991" alt="image" src="https://github.com/user-attachments/assets/2bca97cf-8b26-4598-91f8-6fee989a2759" />


`pycode` is a powerful, Claude Code-style terminal coding agent built in Python 3.11+. Powered by Google AI Studio (`GEMINI_API_KEY`), it brings AI-assisted software engineering directly into your terminal with a clean, decoupled architecture, sandboxed workspace tools, human-in-the-loop security permissions, and a rich, interactive REPL interface.

---

## 🌟 Key Features

- **Decoupled Architecture**: Clean separation between Terminal UI, Tool Engine, and LLM backends via a robust pluggable runtime interface.
- **Unified Event Stream (`events.py`)**: All runtimes emit consistent `AgentEvent` objects (`TextDelta`, `ToolCallEvent`, `ToolResultEvent`, `TurnDone`, `ErrorEvent`), ensuring clean backend execution decoupled from UI rendering.
- **Rich Terminal UI (`rich` + `prompt_toolkit`)**:
  - Interactive chat with syntax-highlighted markdown streaming.
  - Collapsible tool-call panels and unified diff previews for edits.
  - Multi-line editing and command auto-completion.
  - Intuitive approval prompts (`[y/n/always]`) for mutating actions.
- **Secure Workspace Sandboxing (`tools/`)**:
  - All file and search tools (`read_file`, `write_file`, `edit_file`, `list_files`, `grep_search`) operate strictly within the active workspace directory, automatically rejecting path traversal attempts (`../`).
- **Human-in-the-Loop Governance (`permissions.py`)**:
  - **Read-Only Tools** (`read_file`, `list_files`, `grep_search`) execute automatically.
  - **Mutating & Shell Tools** (`write_file`, `edit_file`, `run_command`) require explicit user confirmation before executing, with options to authorize once or for the session (`always`).
- **Pluggable Runtimes**:
  - `sdk`: Direct integration with the `google-genai` SDK using Gemini model function calling loops.
  - `litellm`: Multi-provider LLM backend via `litellm` with automatic model prefixing (e.g., `gemini/`).
  - `adk`, `langgraph`: Architectural stubs / extensible runtime interfaces for alternative agent frameworks.

---

## 🏗️ Project Architecture

```
pycode/
├── src/coding_agent/
│   ├── __init__.py          # Package version & exports
│   ├── cli.py               # Command-line entrypoint & REPL loop
│   ├── config.py            # Environment & configuration management
│   ├── events.py            # Unified AgentEvent definitions
│   ├── permissions.py       # Human-in-the-loop authorization engine
│   ├── prompts.py           # System prompts & developer instructions
│   ├── runtimes/            # Pluggable LLM backends
│   │   ├── base.py          # BaseAgentRuntime interface
│   │   └── sdk_runtime.py   # Google GenAI SDK runtime implementation
│   ├── tools/               # Sandboxed tool engine
│   │   ├── base.py          # Tool registration & decorators
│   │   ├── fs.py            # File system tools (read, write, edit, list, grep)
│   │   └── shell.py         # Subprocess execution (run_command)
│   └── ui/                  # Rich terminal display
│       └── terminal.py      # Stream renderer, diff viewer & prompt panels
├── tests/                   # Pytest test suite
├── AGENTS.md                # Agent instructions & development rules
├── pyproject.toml           # Project dependencies & build metadata
└── README.md                # Documentation
```

---

## 🚀 Setup & Installation

### Prerequisites
- Python 3.11 or higher
- A Google AI Studio API key (`GEMINI_API_KEY`)

### Installation Steps

1. **Clone the repository and create a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1   # On Windows PowerShell
   # source .venv/bin/activate     # On macOS/Linux
   ```

2. **Install the package in editable mode with development dependencies:**
   ```powershell
   pip install -e ".[dev]"
   ```

3. **Configure your API Key:**
   Copy the example environment file and add your Google AI Studio API key:
   ```powershell
   copy .env.example .env
   ```
   Open `.env` and configure your key:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key_here
   ```

---

## 💡 Usage

Launch the agent interactive REPL in the current directory:
```powershell
pycode
```

### Command-Line Options
You can customize the runtime, model, and active workspace directory via flags:
```powershell
pycode --runtime sdk --model gemini-2.5-flash --workdir /path/to/project
```

- `--runtime`: Choose runtime backend (`sdk`, `adk`, `litellm`, `langgraph`). Default: `sdk`.
- `--model`: Specify Gemini model identifier. Default: `gemini-2.5-flash`.
- `--workdir`: Target workspace directory for file and shell operations. Default: Current working directory.

### Slash Commands in REPL
While interacting with `pycode`, use these built-in slash commands:
- `/help` — Display available commands and help info.
- `/clear` — Clear current conversation history and screen.
- `/model [name]` — View or switch the active LLM model.
- `/runtime [name]` — View or switch the active agent runtime.
- `/exit` (or `/quit`) — Exit the `pycode` session.

---

## 🛡️ Safety & Security

- **Path Sandboxing**: `pycode` normalizes and verifies all file paths against the active workspace root. Attempts to read or write outside the workspace are blocked.
- **Shell Execution Safeguards**: Commands executed via `run_command` run inside the workspace root with human approval required.

---

## 🧪 Testing

Run the test suite using `pytest`:
```powershell
pytest
```

---

## 📜 License

Distributed under the MIT License. See `LICENSE` or project files for details.
