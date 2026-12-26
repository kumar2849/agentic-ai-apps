"""The loop: hear a turn, let the model name the moves, keep only the proven ones, let plain code judge."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .evidence import Claim, split_claims
from .model import Model
from .spotter import WINDOW, spot
from .tactics import DEMANDS, Level, judge
from .transcript import YOU, Turn


@dataclass(frozen=True)
class Update:
    turn: int                   # 1-based position in the conversation
    heard: Turn
    new: list[Claim]            # proven moves in this turn
    dropped: list[Claim]        # what the model said without a real quote
    level: Level
    rule: str
    raised: bool                # the level went up on this turn: the moment to warn
    ms: float


@dataclass
class Checker:
    model: Model
    window: int = WINDOW
    turns: list[Turn] = field(default_factory=list)
    evidence: list[tuple[int, Claim]] = field(default_factory=list)
    level: Level = Level.OK
    rule: str = "no scam pattern"

    def hear(self, turn: Turn) -> Update:
        """Your own words are context only: they are never evidence and cost no model call."""
        self.turns.append(turn)
        n, start = len(self.turns), time.perf_counter()
        proven: list[Claim] = []
        dropped: list[Claim] = []
        if turn.speaker != YOU:
            proven, dropped = split_claims(spot(self.model, self.turns, self.window), turn.text)
            self.evidence += [(n, c) for c in proven]
        before = self.level
        level, rule = judge({c.tactic for _, c in self.evidence})
        if level > self.level:                          # a warning is never taken back during a call
            self.level, self.rule = level, rule
        return Update(n, turn, proven, dropped, self.level, self.rule, self.level > before,
                      (time.perf_counter() - start) * 1000)

    @property
    def tactics(self) -> set[str]:
        return {c.tactic for _, c in self.evidence}

    def first_demand(self) -> int | None:
        """The turn of the first request for money, a secret or access."""
        return next((n for n, c in self.evidence if c.tactic in DEMANDS), None)
