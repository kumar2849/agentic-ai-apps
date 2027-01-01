from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compare import Project, gains, unreadable
from .show import as_list, as_text


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="ask-first", description="Which new powers does this change give your program?"
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=["check", "list", "hook"],
        default="check",
        help="check: compare with the last commit (default). list: every power today. hook: for Claude Code",
    )
    parser.add_argument("--base", default="HEAD", help="compare with this commit or branch instead")
    parser.add_argument("--path", type=Path, default=Path("."), help="project folder")
    args = parser.parse_args()
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        if args.command == "hook":
            from .hook import answer

            print(answer(json.load(sys.stdin)), end="")
            return 0
        now = Project.on_disk(args.path)
        if args.command == "list":
            print(as_list(now))
            return 0
        before = Project.at(args.path, args.base, now)
    except (OSError, ValueError) as problem:
        # 2 makes Claude Code stop the edit: a check that could not run must never look like a pass.
        print(f"ask-first could not check this: {problem}", file=sys.stderr)
        return 2
    found, broken = gains(before, now), unreadable(before, now)
    print(as_text(found, broken))
    return 1 if found or broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
