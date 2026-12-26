"""Settings from the environment, or a .env file in the working folder."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .model import OpenAICompatible


def load_env_file(path: Path = Path(".env")) -> None:
    """Minimal .env reader: KEY=value lines, # comments. Never overrides variables already set."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.split(" #", 1)[0].strip().strip("\"'"))


@dataclass
class Settings:
    base_url: str = "http://127.0.0.1:11434/v1"         # Ollama: nothing leaves this computer
    model: str = "gemma4:e4b"
    api_key: str = ""
    reasoning: str = "none"
    whisper_model: str = "small"
    language: str = ""                                   # speech language, e.g. hi or en; empty detects it
    country: str = "in"                                  # which helpline to show: in, us

    @classmethod
    def from_env(cls) -> Settings:
        load_env_file()
        return cls(**{name: os.environ.get(f"SCAM_CHECKER_{name.upper()}", default)
                      for name, default in vars(cls()).items()})

    def client(self) -> OpenAICompatible:
        return OpenAICompatible(self.base_url, self.model, self.api_key, self.reasoning)
