"""A streaming client for any OpenAI-compatible chat endpoint: Ollama, NVIDIA NIM, OpenAI, OpenRouter, vLLM, LM Studio.

Text arrives as deltas; the agent turns them into lines and acts on each line while the model keeps writing.
Reasoning traces (<think>...</think> in content, or a separate reasoning field) never reach the command parser.
"""
from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

import httpx


class Model(Protocol):
    last_ttft_ms: float | None

    def stream(self, messages: list[dict]) -> Iterator[str]: ...


class ModelError(RuntimeError):
    pass


class ThinkFilter:
    """Drop <think>...</think> spans from a stream of deltas, even when tags are split across chunks."""
    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self.inside = False
        self.buf = ""

    def feed(self, chunk: str) -> str:
        self.buf += chunk
        out = []
        while self.buf:
            tag = self.CLOSE if self.inside else self.OPEN
            i = self.buf.find(tag)
            if i >= 0:
                if not self.inside:
                    out.append(self.buf[:i])
                self.buf = self.buf[i + len(tag):]
                self.inside = not self.inside
                continue
            keep = max((k for k in range(1, len(tag)) if self.buf.endswith(tag[:k])), default=0)
            if not self.inside:
                out.append(self.buf[:len(self.buf) - keep])
            self.buf = self.buf[len(self.buf) - keep:]
            break
        return "".join(out)


@dataclass
class OpenAICompatible:
    base_url: str
    model: str
    api_key: str = ""
    temperature: float = 0.0
    max_tokens: int = 512
    timeout_s: float = 120.0
    last_ttft_ms: float | None = None
    reasoning_effort: str = ""                          # "none" keeps thinking models fast; "" sends nothing
    transport: httpx.BaseTransport | None = None        # tests pass httpx.MockTransport

    def stream(self, messages: list[dict]) -> Iterator[str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {"model": self.model, "messages": messages, "temperature": self.temperature,
                "max_tokens": self.max_tokens, "stream": True}
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        url = self.base_url.rstrip("/") + "/chat/completions"
        start = time.perf_counter()
        self.last_ttft_ms = None
        think = ThinkFilter()
        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout_s) as client, \
                    client.stream("POST", url, json=body, headers=headers) as r:
                if r.status_code >= 400:
                    raise ModelError(f"HTTP {r.status_code} from {url}: {r.read()[:300]!r}")
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0].get("delta") or {}
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    text = think.feed(delta.get("content") or "")
                    if text:
                        if self.last_ttft_ms is None:
                            self.last_ttft_ms = (time.perf_counter() - start) * 1000
                        yield text
        except httpx.HTTPError as e:
            raise ModelError(f"{type(e).__name__} talking to {url}: {e}") from e


class ScriptedModel:
    """A model that replays fixed replies, one per turn: for tests and offline benchmarks."""

    def __init__(self, replies: list[str], chunk: int = 7) -> None:
        self.replies = list(replies)
        self.chunk = chunk
        self.calls: list[list[dict]] = []
        self.last_ttft_ms: float | None = 0.0

    def stream(self, messages: list[dict]) -> Iterator[str]:
        self.calls.append(messages)
        reply = self.replies.pop(0) if self.replies else 'done "no more scripted replies"'
        for i in range(0, len(reply), self.chunk):
            yield reply[i:i + self.chunk]
