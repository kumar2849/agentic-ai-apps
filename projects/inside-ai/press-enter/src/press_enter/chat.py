"""Steps 4 and 5: pick one piece, add it to the text, and go round again until the model says stop."""
from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from .model import Model, Notes, softmax
from .pieces import Pieces

# The text this model was trained to see first. You never typed it: the app adds it.
HIDDEN = "You are a helpful AI assistant named SmolLM, trained by Hugging Face"


@dataclass
class Prompt:
    numbers: list[int]
    yours: slice  # which pieces are the ones you typed


@dataclass
class Choice:
    number: int
    share: float                     # how likely the model said this piece was
    options: list[tuple[int, float]]  # the likeliest pieces at this moment
    looked_at: np.ndarray            # where the model looked, one share for each piece so far
    seconds: float


def wrap(pieces: Pieces, question: str, hidden: str = HIDDEN) -> Prompt:
    before = pieces.cut_with_marks(f"<|im_start|>system\n{hidden}<|im_end|>\n<|im_start|>user\n")
    yours = pieces.cut(question)
    after = pieces.cut_with_marks("<|im_end|>\n<|im_start|>assistant\n")
    return Prompt(before + yours + after, slice(len(before), len(before) + len(yours)))


def pick(scores: np.ndarray, temperature: float, dice: np.random.Generator) -> int:
    """Temperature 0 always takes the likeliest piece. Higher values let less likely pieces win sometimes."""
    if temperature <= 0:
        return int(scores.argmax())
    return int(dice.choice(len(scores), p=softmax(scores.astype(np.float64) / temperature)))


def answer(model: Model, pieces: Pieces, prompt: Prompt, *, temperature: float = 0.0, seed: int = 0,
           limit: int = 120, options: int = 5) -> Iterator[Choice]:
    notes, dice, new = Notes(), np.random.default_rng(seed), prompt.numbers
    stop = {pieces.special["<|im_end|>"], pieces.special["<|endoftext|>"]}
    for _ in range(limit):
        start = time.perf_counter()
        scores, looked_at = model.read(new, notes)
        shares = softmax(scores)
        number = pick(scores, temperature, dice)
        likeliest = [(int(i), float(shares[i])) for i in np.argsort(-shares)[:options]]
        yield Choice(number, float(shares[number]), likeliest, looked_at, time.perf_counter() - start)
        if number in stop:
            return
        new = [number]  # the answer so far is fed back in: this loop is the whole "typing" effect
