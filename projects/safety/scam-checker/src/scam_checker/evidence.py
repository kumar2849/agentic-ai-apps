"""No quote, no claim: a move only counts if the words the model quotes were really said.

Models paraphrase, and sometimes invent. The check is plain string matching on what was heard, ignoring case, spacing
and punctuation, so it works the same for English, Hindi and Hinglish.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .tactics import TACTICS

_CLAIM = re.compile(r"^[\s\-*\d.]*([a-z_]+)\s*[|:]\s*(.+?)\s*$")


@dataclass(frozen=True)
class Claim:
    tactic: str
    quote: str


def words(text: str) -> list[str]:
    """Lowercase words. Hindi vowel signs stay with their word; punctuation and symbols are dropped."""
    text = unicodedata.normalize("NFC", text).casefold()
    text = re.sub(r"['’`]", "", text)
    kept = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in text)
    return kept.split()


def was_said(quote: str, heard: str) -> bool:
    q, h = words(quote), words(heard)
    return bool(q) and any(h[i:i + len(q)] == q for i in range(len(h) - len(q) + 1))


def read_claims(reply: str) -> list[Claim]:
    """The model's lines, "tactic | exact words". Anything else, including unknown tactics, is ignored."""
    out = []
    for line in reply.splitlines():
        m = _CLAIM.match(line)
        if m and m[1] in TACTICS:
            out.append(Claim(m[1], m[2].strip().strip("\"'“”‘’").strip()))
    return out


def split_claims(claims: list[Claim], heard: str) -> tuple[list[Claim], list[Claim]]:
    """(proven, thrown out): proven claims quote at least two words, or one long one, that were really said."""
    proven, dropped = [], []
    for c in claims:
        enough = len(words(c.quote)) >= 2 or len("".join(words(c.quote))) >= 6
        (proven if enough and was_said(c.quote, heard) else dropped).append(c)
    return proven, dropped
