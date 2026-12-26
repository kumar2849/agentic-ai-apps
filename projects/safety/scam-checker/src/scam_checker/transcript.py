"""Turns of a conversation, from the formats people actually have: a call transcript, a pasted message, a test case."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

CALLER, YOU = "caller", "you"
SPEAKERS = {"caller": CALLER, "c": CALLER, "scammer": CALLER, "agent": CALLER, "them": CALLER, "sender": CALLER,
            "you": YOU, "y": YOU, "receiver": YOU, "me": YOU, "victim": YOU}
_NAMES = "|".join(sorted(SPEAKERS, key=len, reverse=True))
_LINE = re.compile(rf"^\s*({_NAMES})\s*:\s*(.*)$", re.I)
_INLINE = re.compile(rf"(?<!\S)({_NAMES})\s*:\s", re.I)


@dataclass(frozen=True)
class Turn:
    speaker: str
    text: str


@dataclass
class Case:
    id: str
    scam: bool
    kind: str
    lang: str
    turns: list[Turn] = field(default_factory=list)


def parse(text: str) -> list[Turn]:
    """Labelled lines ("Caller: ..."), one long labelled line, or plain text: then every line is the caller's."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) <= 2 and len(_INLINE.findall(text)) > 1:
        parts = _INLINE.split(text)[1:]
        return [Turn(SPEAKERS[parts[i].lower()], parts[i + 1].strip()) for i in range(0, len(parts) - 1, 2)
                if parts[i + 1].strip()]
    turns: list[Turn] = []
    for line in lines:
        m = _LINE.match(line)
        turns.append(Turn(SPEAKERS[m[1].lower()], m[2].strip()) if m else Turn(CALLER, line.strip()))
    return [t for t in turns if t.text]


def parse_cases(text: str) -> list[Case]:
    """The test-case format: a header "=== id | scam or genuine | kind | language", then C: and Y: lines."""
    cases: list[Case] = []
    for line in text.splitlines():
        if line.startswith("==="):
            cid, label, kind, lang = (p.strip() for p in line.strip("= \t").split("|"))
            if label not in {"scam", "genuine"}:
                raise ValueError(f"{cid}: label must be scam or genuine, not {label!r}")
            cases.append(Case(cid, label == "scam", kind, lang))
        elif line.strip() and not line.startswith("#"):
            if not cases:
                raise ValueError("a turn before the first === header")
            cases[-1].turns += parse(line)
    return cases
