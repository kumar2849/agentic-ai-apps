"""scam-checker check | call | listen | eval | doctor"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path

from .advice import advice
from .checker import Checker, Update
from .config import Settings
from .evaluate import evaluate, load
from .model import ModelError
from .tactics import TACTICS, Level
from .transcript import YOU, Turn, parse

COLOUR = {Level.OK: "\033[32m", Level.CAREFUL: "\033[33m", Level.SCAM: "\033[31m"}


def paint(text: str, level: Level) -> str:
    return f"{COLOUR[level]}{text}\033[0m" if sys.stdout.isatty() else text


def show(u: Update) -> None:
    print(f"{u.turn:>3} {'You' if u.heard.speaker == YOU else 'Caller'}: {u.heard.text}")
    for c in u.new:
        print(f"      ! {TACTICS[c.tactic].label}: \"{c.quote}\"")
    if u.raised:
        print(paint(f"    {u.level.name} at turn {u.turn}: {u.rule}", u.level), flush=True)


def watch(turns: Iterable[Turn], settings: Settings) -> Checker:
    checker = Checker(settings.client())
    for turn in turns:
        u = checker.hear(turn)
        show(u)
        if u.raised:
            for line in advice(u.level, checker.tactics, settings.country):
                print(f"      -> {line}", flush=True)
    return checker


def finish(checker: Checker) -> int:
    if checker.level is Level.OK:
        print(paint("\nNo scam pattern found. That is not a guarantee: never share an OTP or PIN.", Level.OK))
    elif checker.level is Level.CAREFUL:
        print(paint(f"\nCAREFUL: {checker.rule}.", Level.CAREFUL))
    else:
        print(paint(f"\nSCAM: {checker.rule}.", Level.SCAM))
    return int(checker.level)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):                 # Hindi on a Windows console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="scam-checker", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="a transcript or a pasted message: a file, or - for standard input")
    p.add_argument("path")
    p = sub.add_parser("call", help="a recorded call (wav, mp3, m4a)")
    p.add_argument("path")
    sub.add_parser("listen", help="live, from the microphone: put the call on speaker")
    p = sub.add_parser("eval", help="score a method on labelled calls")
    p.add_argument("cases", help="a case file, or public for BothBosu/scam-dialogue")
    p.add_argument("--method", choices=["evidence", "ask", "ask-short", "keywords"], default="evidence")
    p.add_argument("--split", choices=["train", "test"], default="test")
    p.add_argument("--per-kind", type=int, default=20)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", type=Path)
    sub.add_parser("doctor", help="check the model answers")
    a = ap.parse_args(argv)
    settings = Settings.from_env()
    try:
        if a.command == "check":
            text = sys.stdin.read() if a.path == "-" else Path(a.path).read_text(encoding="utf-8")
            return finish(watch(parse(text), settings))
        if a.command in {"call", "listen"}:
            from . import listen
            if a.command == "call":
                return finish(watch(listen.from_file(a.path, settings.whisper_model, settings.language), settings))
            print("Listening. Put the call on speaker. Ctrl+C stops. Nothing is recorded.")
            return finish(watch(listen.from_microphone(settings.whisper_model, settings.language), settings))
        if a.command == "eval":
            cases = load(a.cases, a.split, a.per_kind, a.seed)
            model = None if a.method == "keywords" else settings.client()
            done = evaluate(cases, a.method, model, a.out, lambda r: print(
                f"{'ok ' if bool(r.alarm) == r.scam else 'BAD'} {r.id:<10} {'scam' if r.scam else 'genuine':<8}"
                f"{r.kind:<24}alarm {r.alarm or '-'} of {r.turns}", file=sys.stderr, flush=True))
            print(json.dumps({"method": a.method, "model": None if model is None else settings.model} | done, indent=1))
            return 0
        reply = settings.client().ask("Answer with one word.", "Say ready.")
        print(f"model {settings.model} at {settings.base_url}: {reply}")
        return 0
    except KeyboardInterrupt:
        return 0
    except (ModelError, OSError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
