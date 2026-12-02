"""Configuration loading for pycode."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    """Runtime configuration for the coding agent."""

    api_key: str
    model: str = "gemini-3.5-flash-lite"
    runtime: str = "sdk"
    workdir: Path = Path(".")
    max_steps: int = 20

    @classmethod
    def from_env(
        cls,
        runtime: str = "sdk",
        model: str | None = None,
        workdir: str | Path = ".",
        max_steps: int = 20,
    ) -> "Config":
        """Load configuration from environment variables and .env file."""
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_google_ai_studio_api_key_here":
            raise ValueError(
                "GEMINI_API_KEY is missing. Set it in your .env file or environment."
            )

        resolved_model = model or os.getenv("PYCODE_MODEL", "gemini-2.5-flash").strip()
        resolved_workdir = Path(workdir).expanduser().resolve()
        if not resolved_workdir.is_dir():
            raise ValueError(f"Workspace directory does not exist: {resolved_workdir}")

        return cls(
            api_key=api_key,
            model=resolved_model,
            runtime=runtime,
            workdir=resolved_workdir,
            max_steps=max_steps,
        )
