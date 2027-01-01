"""Steps 2 and 3: pieces go in, one score for every possible next piece comes out.

This is the whole Llama design that many open chat models share, in plain NumPy. Each layer does two things:
  look back  ("attention")     every piece collects information from the pieces before it
  think      ("feed-forward")  every piece is worked on alone, with what it has collected
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .files import read_weights


@dataclass
class Notes:
    """What the model keeps from the pieces it has already read, so it never reads them twice (the "KV cache")."""
    keys: dict[int, np.ndarray] = field(default_factory=dict)
    values: dict[int, np.ndarray] = field(default_factory=dict)
    length: int = 0


def softmax(x: np.ndarray) -> np.ndarray:
    """Turn scores into shares that add up to 1."""
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


class Model:
    def __init__(self, config: dict, weights: dict[str, np.ndarray]):
        self.w = weights
        self.layers, self.heads = config["num_hidden_layers"], config["num_attention_heads"]
        self.kv_heads, self.eps = config["num_key_value_heads"], config["rms_norm_eps"]
        self.head_size = config["hidden_size"] // self.heads
        self.max_length = config["max_position_embeddings"]
        self.speeds = config["rope_theta"] ** (-np.arange(0, self.head_size, 2) / self.head_size)
        if not config["tie_word_embeddings"]:
            raise ValueError("only models that use one table for reading and for scoring are supported")

    @classmethod
    def load(cls, folder: Path) -> Model:
        return cls(json.loads((folder / "config.json").read_text()), read_weights(folder / "model.safetensors"))

    @property
    def size(self) -> int:
        return sum(w.size for w in self.w.values())

    def _norm(self, x: np.ndarray, name: str) -> np.ndarray:
        """Keep the numbers at a steady size, or they would explode after a few layers."""
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + self.eps) * self.w[name]

    def _turn(self, x: np.ndarray, start: int) -> np.ndarray:
        """Mark each piece's place in the text by turning its numbers by an angle that grows with the position."""
        angle = np.arange(start, start + x.shape[1])[:, None] * self.speeds
        cos, sin = (np.concatenate([f(angle)] * 2, axis=-1).astype(np.float32) for f in (np.cos, np.sin))
        half = self.head_size // 2
        return x * cos + np.concatenate([-x[..., half:], x[..., :half]], axis=-1) * sin

    def _look_back(self, x: np.ndarray, layer: int, notes: Notes) -> tuple[np.ndarray, np.ndarray]:
        at, n = f"model.layers.{layer}.self_attn.", len(x)

        def split(name: str, heads: int) -> np.ndarray:
            return (x @ self.w[at + name].T).reshape(n, heads, self.head_size).transpose(1, 0, 2)

        q = self._turn(split("q_proj.weight", self.heads), notes.length)        # what am I looking for?
        k = self._turn(split("k_proj.weight", self.kv_heads), notes.length)     # what do I have to offer?
        v = split("v_proj.weight", self.kv_heads)                               # what do I hand over?
        if layer in notes.keys:
            k = np.concatenate([notes.keys[layer], k], axis=1)
            v = np.concatenate([notes.values[layer], v], axis=1)
        notes.keys[layer], notes.values[layer] = k, v

        share = self.heads // self.kv_heads
        scores = q @ np.repeat(k, share, axis=0).transpose(0, 2, 1) / np.sqrt(self.head_size, dtype=np.float32)
        total = k.shape[1]
        scores += np.triu(np.full((n, total), -np.inf, dtype=np.float32), k=total - n + 1)  # no looking ahead
        looks = softmax(scores)
        found = (looks @ np.repeat(v, share, axis=0)).transpose(1, 0, 2).reshape(n, -1)
        return found @ self.w[at + "o_proj.weight"].T, looks[:, -1].mean(axis=0)

    def _think(self, x: np.ndarray, layer: int) -> np.ndarray:
        at = f"model.layers.{layer}.mlp."
        gate = x @ self.w[at + "gate_proj.weight"].T
        gate = gate / (1 + np.exp(-np.clip(gate, -80, 80)))
        return (gate * (x @ self.w[at + "up_proj.weight"].T)) @ self.w[at + "down_proj.weight"].T

    def read(self, numbers: list[int], notes: Notes) -> tuple[np.ndarray, np.ndarray]:
        """Read new pieces. Returns a score for every possible next piece, and where the last piece looked."""
        if notes.length + len(numbers) > self.max_length:
            raise ValueError(f"the conversation is longer than {self.max_length} pieces")
        x = self.w["model.embed_tokens.weight"][numbers]
        looks = []
        for layer in range(self.layers):
            at = f"model.layers.{layer}."
            found, look = self._look_back(self._norm(x, at + "input_layernorm.weight"), layer, notes)
            x = x + found
            x = x + self._think(self._norm(x, at + "post_attention_layernorm.weight"), layer)
            looks.append(look)
        notes.length += len(numbers)
        last = self._norm(x[-1], "model.norm.weight")
        return self.w["model.embed_tokens.weight"] @ last, np.mean(looks, axis=0)
