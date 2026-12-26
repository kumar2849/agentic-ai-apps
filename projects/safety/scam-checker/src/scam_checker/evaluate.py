"""Score a method on labelled calls: how many scams it stops, how early, and how often it scares people for nothing."""
from __future__ import annotations

import csv
import json
import random
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx

from .baselines import ASK, ASK_SHORT, ask, keywords
from .checker import Checker
from .model import Model
from .tactics import Level
from .transcript import YOU, Case, parse, parse_cases

# BothBosu/scam-dialogue, Apache-2.0: synthetic calls written by another model, not by this project.
PUBLIC = ("https://huggingface.co/datasets/BothBosu/scam-dialogue/resolve/"
          "321b961b5ae353e19ed479b960658dcd223d5e06/scam-dialogue_{split}.csv")


@dataclass
class Result:
    id: str
    scam: bool
    kind: str
    lang: str
    turns: int
    alarm: int | None           # the turn of the SCAM warning
    careful: int | None = None  # the turn of the first CAREFUL or SCAM
    demand: int | None = None   # the turn of the first proven demand
    dropped: int = 0            # claims thrown out: the quote was not in what was said
    rule: str = ""
    evidence: list = None  # type: ignore[assignment]
    seconds: float = 0.0


def public_cases(split: str, per_kind: int, seed: int, cache: Path) -> list[Case]:
    """A fixed random sample, the same number of calls of every kind."""
    path = cache / f"scam-dialogue_{split}.csv"
    if not path.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        r = httpx.get(PUBLIC.format(split=split), follow_redirects=True, timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    kinds: dict[str, list[Case]] = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as fh:
        for i, row in enumerate(csv.DictReader(fh)):
            label = (row.get("label") or row.get("labels") or "").strip()
            kind, scam = row["type"], label in {"1", "1.0"}
            kinds[kind].append(Case(f"{split}-{i}", scam, kind, "en", parse(row["dialogue"])))
    rng = random.Random(seed)
    return [c for kind in sorted(kinds) for c in rng.sample(kinds[kind], min(per_kind, len(kinds[kind])))]


def load(name: str, split: str = "test", per_kind: int = 20, seed: int = 7,
         cache: Path = Path("runs/data")) -> list[Case]:
    return public_cases(split, per_kind, seed, cache) if name == "public" \
        else parse_cases(Path(name).read_text(encoding="utf-8"))


def run_case(case: Case, method: str, model: Model | None) -> Result:
    start = time.perf_counter()
    out = Result(case.id, case.scam, case.kind, case.lang, len(case.turns), None, evidence=[])
    if method == "keywords":
        out.alarm = keywords(case.turns)
    elif method in {"ask", "ask-short"}:
        out.alarm = ask(model, case.turns, ASK if method == "ask" else ASK_SHORT)
    else:
        checker = Checker(model)
        for turn in case.turns:
            u = checker.hear(turn)
            out.dropped += len(u.dropped)
            if u.raised and out.careful is None:
                out.careful = u.turn
            if u.raised and u.level is Level.SCAM:
                out.alarm = u.turn
        out.rule, out.demand = checker.rule, checker.first_demand()
        out.evidence = [[n, c.tactic, c.quote] for n, c in checker.evidence]
    out.seconds = round(time.perf_counter() - start, 2)
    return out


def summary(results: list[Result]) -> dict:
    scams, genuine = [r for r in results if r.scam], [r for r in results if not r.scam]
    caught = [r for r in scams if r.alarm]
    false = [r for r in genuine if r.alarm]
    positions = sorted(r.alarm / r.turns for r in caught)
    return {
        "scams": len(scams), "caught": len(caught),
        "genuine": len(genuine), "false_alarms": len(false),
        "careful_on_genuine": sum(1 for r in genuine if r.careful and not r.alarm),
        "precision": round(len(caught) / max(1, len(caught) + len(false)), 3),
        "recall": round(len(caught) / max(1, len(scams)), 3),
        "before_or_at_first_demand": sum(1 for r in caught if r.demand is None or r.alarm <= r.demand),
        "median_alarm_position": round(positions[len(positions) // 2], 2) if positions else None,
        "claims_thrown_out": sum(r.dropped for r in results),
        "seconds_per_call": round(sum(r.seconds for r in results) / max(1, len(results)), 2),
    }


def evaluate(cases: list[Case], method: str, model: Model | None, out: Path | None = None, progress=None) -> dict:
    results = []
    fh = None
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        fh = out.open("w", encoding="utf-8", newline="\n")
    try:
        for case in cases:
            r = run_case(case, method, model)
            results.append(r)
            if fh:
                fh.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
                fh.flush()
            if progress:
                progress(r)
    finally:
        if fh:
            fh.close()
    return summary(results) | {"turns_of_caller": sum(1 for c in cases for t in c.turns if t.speaker != YOU)}
