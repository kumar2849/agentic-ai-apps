"""repo-check check | agent | eval"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checker import Report, check
from .evaluate import evaluate, load
from .github import GitHub, GitHubError
from .rules import ADVICE, Level
from .signs import NAMES

COLOUR = {Level.NOTHING_FOUND: "\033[32m", Level.CAREFUL: "\033[33m", Level.STOP: "\033[31m"}
TITLE = {Level.NOTHING_FOUND: "NO WARNING SIGNS FOUND", Level.CAREFUL: "CAREFUL", Level.STOP: "STOP"}


def show(report: Report) -> None:
    title = TITLE[report.level]
    if sys.stdout.isatty():
        title = f"{COLOUR[report.level]}{title}\033[0m"
    print(f"{report.name}\n  {title}" + ("" if report.level is Level.NOTHING_FOUND else f": {report.reason}"))
    for s in report.signs:
        print(f"    ! {s.says}\n        {s.proof}")
    for note in report.notes:
        print(f"    ? not checked: {note}")
    for line in ADVICE[report.level]:
        print(f"    -> {line}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="repo-check", description="Check a GitHub project before you install it.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="one or more projects: a link or owner/name")
    p.add_argument("projects", nargs="+")
    p.add_argument("--json", action="store_true")
    sub.add_parser("agent", help="run as a tool for coding agents (MCP over standard input)")
    p = sub.add_parser("eval", help="score a method on saved cases")
    p.add_argument("cases", type=Path)
    p.add_argument("--method", choices=["check", "stars", "ask"], default="check")
    p.add_argument("--without", action="append", choices=NAMES, default=[], help="leave a sign out")
    p.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.command == "agent":
            from .server import build
            build().run()
            return 0
        if a.command == "eval":
            done = evaluate(load(a.cases), a.method, frozenset(a.without), lambda r: print(
                f"{r['id']:<14}{'fake' if r['fake'] else 'genuine':<9}{r['answer']:<14}{' '.join(r.get('signs', []))}",
                file=sys.stderr, flush=True))
            if a.out:
                a.out.parent.mkdir(parents=True, exist_ok=True)
                a.out.write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(json.dumps(done["summary"], indent=1))
            return 0
        github, worst, reports = GitHub(), Level.NOTHING_FOUND, []
        for name in a.projects:
            report = check(github.facts(name))
            worst = max(worst, report.level)
            reports.append(report.to_dict()) if a.json else show(report)
        if a.json:
            print(json.dumps(reports, indent=1, ensure_ascii=False))
        return int(worst)
    except KeyboardInterrupt:
        return 130
    except (GitHubError, OSError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
