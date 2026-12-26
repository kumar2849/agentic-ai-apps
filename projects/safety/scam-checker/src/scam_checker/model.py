"""One small client for any OpenAI-compatible chat endpoint: Ollama, NVIDIA NIM, OpenAI, OpenRouter, vLLM, LM Studio."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import httpx


class Model(Protocol):
    def ask(self, system: str, user: str) -> str: ...


class ModelError(RuntimeError):
    pass


@dataclass
class OpenAICompatible:
    base_url: str
    model: str
    api_key: str = ""
    reasoning_effort: str = ""                          # "none" keeps thinking models fast; "" sends nothing
    max_tokens: int = 300
    timeout_s: float = 120.0
    transport: httpx.BaseTransport | None = None        # tests pass httpx.MockTransport

    def ask(self, system: str, user: str) -> str:
        body = {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        url = self.base_url.rstrip("/") + "/chat/completions"
        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout_s) as client:
                r = client.post(url, json=body, headers=headers)
        except httpx.HTTPError as e:
            raise ModelError(f"{type(e).__name__} talking to {url}: {e}") from e
        if r.status_code >= 400:
            raise ModelError(f"HTTP {r.status_code} from {url}: {r.text[:300]}")
        try:
            text = r.json()["choices"][0]["message"].get("content") or ""
        except (ValueError, KeyError, IndexError) as e:
            raise ModelError(f"unexpected reply from {url}: {r.text[:200]}") from e
        return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


@dataclass
class ScriptedModel:
    """A model whose reply is computed by a plain function: for tests, with no network and no GPU."""
    reply: Callable[[str], str]

    def ask(self, system: str, user: str) -> str:
        return self.reply(user)
