"""What the signs add up to. Plain code: the same signs always give the same answer, and every rule can be argued with.

There is no "safe". The best answer is that no warning sign was found.
"""
from __future__ import annotations

from enum import IntEnum


class Level(IntEnum):
    NOTHING_FOUND = 0
    CAREFUL = 1
    STOP = 2


TRAP = {"paste_command", "hidden_page", "false_badge"}
DOUBT = {"installer_elsewhere", "borrowed_name", "stars_no_forks", "new_owner"}


def judge(signs: set[str]) -> tuple[Level, str]:
    """The answer for a set of signs, and the rule that gave it."""
    if "installer_elsewhere" in signs and signs & TRAP:
        return Level.STOP, "a Windows app that is only offered through a page like this is how fake installers work"
    if signs & TRAP and len(signs & DOUBT) >= 2:
        return Level.STOP, "a risky page, from a project that gives no reason to trust it"
    if "borrowed_name" in signs and signs & {"stars_no_forks", "new_owner"}:
        return Level.STOP, "it uses a known name without being that project"
    if {"installer_elsewhere", "stars_no_forks"} <= signs:
        return Level.STOP, "popular on paper, and its app is only offered somewhere else"
    if signs:
        return Level.CAREFUL, "one or two warning signs: look closer before you install it"
    return Level.NOTHING_FOUND, "no warning signs found"


ADVICE = {
    Level.STOP: ("Do not install it, and do not paste any command it gives you.",
                 "Start from the official website of the tool you want and follow its link to GitHub.",
                 "You can report the project on its GitHub page: owner's profile, then “Block or report”."),
    Level.CAREFUL: ("Find the official website of the tool and check that it links to this exact project.",
                    "Read what an install command does before you run it."),
    Level.NOTHING_FOUND: ("This is not a guarantee: the code itself was not checked.",),
}
