from __future__ import annotations

import argparse
import codecs
import sys
from pathlib import Path

from .chat import answer, wrap
from .files import MODELS, fetch
from .model import Model
from .page import as_page
from .pieces import Pieces
from .show import as_text, record


def main() -> int:
    parser = argparse.ArgumentParser(prog="press-enter", description="See what happens after you press Enter.")
    parser.add_argument("question", help='for example "Why is the sky blue?"')
    parser.add_argument("--model", choices=list(MODELS), default="small", help="small: 724 MB. tiny: 269 MB")
    parser.add_argument("--temperature", type=float, default=0.0, help="0: always the likeliest piece (default)")
    parser.add_argument("--seed", type=int, default=0, help="another number gives another answer above temperature 0")
    parser.add_argument("--limit", type=int, default=120, help="longest answer, in pieces")
    parser.add_argument("--page", type=Path, metavar="FILE.html", help="also write a page you can click through")
    args = parser.parse_args()
    if not args.question.strip() or args.limit < 1 or args.temperature < 0:
        parser.error("give a question, a --limit of 1 or more and a --temperature of 0 or more")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    try:
        folder = fetch(args.model)
        pieces, model = Pieces.load(folder / "tokenizer.json"), Model.load(folder)
        prompt = wrap(pieces, args.question)
        # An emoji can arrive in several pieces: the decoder waits until it is whole.
        choices, letters = [], codecs.getincrementaldecoder("utf-8")(errors="replace")
        print()
        for choice in answer(model, pieces, prompt, temperature=args.temperature, seed=args.seed, limit=args.limit):
            choices.append(choice)
            if choice.number not in pieces.special.values():
                print(letters.decode(pieces.raw(choice.number)), end="", flush=True)
        print()
    except (OSError, RuntimeError, ValueError) as problem:
        print(f"press-enter: {problem}", file=sys.stderr)
        return 1
    run = record(args.question, MODELS[args.model].repo.split("/")[1], model, pieces, prompt, choices)
    print(as_text(run))
    if args.page:
        args.page.write_text(as_page(run), encoding="utf-8")
        print(f"Open {args.page} in your browser to click through the answer.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
