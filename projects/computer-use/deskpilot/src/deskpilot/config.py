"""Settings from the environment, or a .env file in the working folder. CLI flags override both."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_env_file(path: Path = Path(".env")) -> None:
    """Minimal .env reader: KEY=value lines, # comments. Never overrides variables already set."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split(" #", 1)[0].strip().strip('"').strip("'")      # inline comments
        os.environ.setdefault(key.strip(), value)


def _bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    base_url: str = "http://127.0.0.1:11434/v1"      # Ollama; any OpenAI-compatible endpoint works
    model: str = "gemma4:e4b"
    api_key: str = ""
    reasoning: str = "none"                          # thinking models plan a click in 0.5 s, not 60 s, without it
    vision: bool = True
    confirm: str = "risky"
    max_steps: int = 25
    whisper_model: str = "base.en"
    runs_dir: str = "runs"

    @classmethod
    def from_env(cls) -> Settings:
        load_env_file()
        d = cls()
        return cls(
            base_url=os.environ.get("DESKPILOT_BASE_URL", d.base_url),
            model=os.environ.get("DESKPILOT_MODEL", d.model),
            api_key=os.environ.get("DESKPILOT_API_KEY", d.api_key),
            reasoning=os.environ.get("DESKPILOT_REASONING", d.reasoning),
            vision=_bool("DESKPILOT_VISION", d.vision),
            confirm=os.environ.get("DESKPILOT_CONFIRM", d.confirm),
            max_steps=int(os.environ.get("DESKPILOT_MAX_STEPS", d.max_steps)),
            whisper_model=os.environ.get("DESKPILOT_WHISPER_MODEL", d.whisper_model),
            runs_dir=os.environ.get("DESKPILOT_RUNS_DIR", d.runs_dir),
        )
