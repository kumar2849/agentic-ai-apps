"""Facts in, answer out."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .facts import Facts
from .rules import ADVICE, Level, judge
from .signs import Sign, find_signs


@dataclass(frozen=True)
class Report:
    name: str
    level: Level
    reason: str
    signs: tuple[Sign, ...]
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {"project": self.name, "answer": self.level.name, "reason": self.reason,
                "signs": [asdict(s) for s in self.signs], "advice": list(ADVICE[self.level]),
                "could_not_check": list(self.notes)}


def check(facts: Facts, ignore: frozenset[str] = frozenset()) -> Report:
    """`ignore` leaves signs out, so the evaluation can show what each one is worth."""
    signs = tuple(s for s in find_signs(facts) if s.id not in ignore)
    level, reason = judge({s.id for s in signs})
    return Report(facts.name, level, reason, signs, tuple(facts.notes))
