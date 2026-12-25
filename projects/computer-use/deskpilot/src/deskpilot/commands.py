"""The command language the model writes: one action per line, executed as soon as the line is complete.

    click 12            right_click 12        double_click 12
    click_xy 640 380    type 7 "hello"        type "hello"
    key ctrl+l          scroll down 3         open "notepad"
    wait 1.5            ask "Which file?"     done "Saved the note"

Element ids come from the numbered list (and marks) in the observation. A small, strict grammar is what makes
line-by-line streaming possible: every line is a complete, checkable action, so the first click can run while the
model is still writing the second line.
"""
from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

VERBS = {"click", "right_click", "double_click", "click_xy", "type", "key", "scroll", "open", "wait", "ask", "done"}
TERMINAL = {"ask", "done"}
KEY_RE = re.compile(r"^[a-z0-9]+(\+[a-z0-9]+)*$")
MAX_TEXT = 2000


class CommandError(ValueError):
    """A line the model wrote that is not a valid command."""


@dataclass(frozen=True)
class Command:
    verb: str
    target: int | None = None          # element id
    text: str | None = None            # text to type, app to open, question, summary, key combo
    x: int | None = None
    y: int | None = None
    amount: float | None = None        # scroll clicks or wait seconds
    raw: str = field(default="", compare=False)

    @property
    def terminal(self) -> bool:
        return self.verb in TERMINAL

    def describe(self) -> str:
        return self.raw or self.verb


def _int(token: str, what: str) -> int:
    try:
        return int(token)
    except ValueError:
        raise CommandError(f"{what} must be a whole number, got {token!r}") from None


def parse(line: str) -> Command:
    """Parse one line. Raises CommandError with a message the model can act on."""
    raw = line.strip()
    if raw.startswith("- "):          # models like bullet lists; tolerate the dash, nothing else
        raw = raw[2:].strip()
    try:
        parts = shlex.split(raw, posix=True)
    except ValueError as e:
        raise CommandError(f"unbalanced quotes in {raw!r}") from e
    if not parts:
        raise CommandError("empty line")
    verb, args = parts[0].lower(), parts[1:]
    if verb not in VERBS:
        raise CommandError(f"unknown command {verb!r}; use one of: {', '.join(sorted(VERBS))}")

    if verb in {"click", "right_click", "double_click"}:
        if len(args) != 1:
            raise CommandError(f"{verb} takes one element id: {verb} 12")
        return Command(verb, target=_int(args[0], "element id"), raw=raw)
    if verb == "click_xy":
        if len(args) != 2:
            raise CommandError("click_xy takes two pixel numbers: click_xy 640 380")
        return Command(verb, x=_int(args[0], "x"), y=_int(args[1], "y"), raw=raw)
    if verb == "type":
        if len(args) == 1:
            target, text = None, args[0]
        elif len(args) == 2:
            target, text = _int(args[0], "element id"), args[1]
        else:
            raise CommandError('type takes optional element id and quoted text: type 7 "hello"')
        if len(text) > MAX_TEXT:
            raise CommandError(f"text longer than {MAX_TEXT} characters")
        return Command(verb, target=target, text=text, raw=raw)
    if verb == "key":
        if len(args) != 1 or not KEY_RE.match(args[0].lower()):
            raise CommandError("key takes one combo like ctrl+l, enter, alt+tab")
        return Command(verb, text=args[0].lower(), raw=raw)
    if verb == "scroll":
        if not args or args[0].lower() not in {"up", "down"}:
            raise CommandError("scroll takes up or down and an optional count: scroll down 3")
        amount = float(_int(args[1], "count")) if len(args) > 1 else 3.0
        return Command(verb, text=args[0].lower(), amount=max(1.0, min(amount, 20.0)), raw=raw)
    if verb == "wait":
        try:
            seconds = float(args[0]) if args else 1.0
        except ValueError:
            raise CommandError("wait takes seconds: wait 1.5") from None
        return Command(verb, amount=max(0.1, min(seconds, 10.0)), raw=raw)
    # open, ask, done: one quoted string
    if len(args) != 1:
        raise CommandError(f'{verb} takes one quoted string: {verb} "..."')
    return Command(verb, text=args[0], raw=raw)


ATTEMPT_RE = re.compile(r"""^(- )?[a-z_]+(\s+[\w"'.+:/-]+){0,4}$""")


def is_command_line(line: str) -> bool:
    head = line.strip().removeprefix("- ").split(" ", 1)[0].lower()
    return head in VERBS


def looks_like_command(line: str) -> bool:
    """A known verb, or a short lowercase line shaped like one ("tap 3"): worth parsing so the error goes back.

    Prose ("Sure, here is the plan:") is skipped instead, so a chatty model still gets its real commands run.
    """
    s = line.strip()
    return is_command_line(s) or bool(ATTEMPT_RE.match(s))


def stream_lines(chunks: Iterable[str]) -> Iterator[str]:
    """Turn streamed text deltas into complete lines, as soon as each newline arrives."""
    buf = ""
    for chunk in chunks:
        buf += chunk
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            if line.strip():
                yield line
    if buf.strip():
        yield buf
