"""The warning signs. Each one is a plain check that returns its own proof, or nothing.

One sign alone proves little: good projects are new, small, or have few forks. That is why a sign is never a verdict.
See rules.py.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .facts import Facts
from .pages import words_of

NEW_OWNER_DAYS = 30
STARS_WORTH_FAKING = 50
KNOWN_STARS = 1000

_SHELL = re.compile(r"power\s?shell|command prompt|terminal|win(?:dows)?\s*\+\s*[rx]\b|run dialog", re.I)
_PASTE = re.compile(r"\bpaste\b|ctrl\s*\+\s*v\b|copy (?:this|the) command|press win(?:dows)?\s*\+\s*[rx]\b", re.I)
_BADGE = re.compile(r"(?:verified|approved|checked|scanned) by github|trusted repository", re.I)
_WINDOWS_APP = re.compile(r"windows\s*(?:10|11)|\bwindows installer\b|\.exe\b", re.I)
_SETUP = re.compile(r"\b(?:install(?:er|ation)?|set\s?up|download|get started|get it (?:for|on)|deploy on|run on)\b",
                    re.I)


@dataclass(frozen=True)
class Sign:
    id: str
    says: str           # what the person is told
    proof: str          # the exact words or numbers behind it


def quote(text: str, m: re.Match[str]) -> str:
    """The piece of the page around a match, word for word."""
    start = max(text.rfind("·", 0, m.start()) + 1, m.start() - 70)
    end = text.find("·", m.end())
    return f"“{text[start:min(end if end > 0 else len(text), m.end() + 70)].strip()}”"


def paste_command(f: Facts) -> Sign | None:
    """The page tells visitors to open a command window and paste something into it."""
    if not f.page or not _SHELL.search(f.page.text):
        return None
    m = _PASTE.search(f.page.text)
    if not m:
        return None
    return Sign("paste_command", "its page tells you to run a command on your computer", quote(f.page.text, m))


def false_badge(f: Facts) -> Sign | None:
    """The page vouches for itself in GitHub's name. GitHub does not check projects or hand out such a badge."""
    m = _BADGE.search(f.page.text) if f.page else None
    return Sign("false_badge", "its page claims that GitHub vouches for it", f"“{m[0]}”") if m else None


def hidden_page(f: Facts) -> Sign | None:
    """The page is one coded block that is only unlocked in your browser, so nobody can read it first."""
    if not f.page or not f.page.scrambled:
        return None
    return Sign("hidden_page", "its page hides what it contains",
                f"{f.page.scrambled:,} coded characters, unlocked only in your browser")


def installer_elsewhere(f: Facts) -> Sign | None:
    """It promises a Windows app, offers no file on GitHub, and sends you to its own web page instead."""
    text = words_of(f.readme)
    if not f.page or f.releases or not (_WINDOWS_APP.search(text) and _SETUP.search(text)):
        return None
    return Sign("installer_elsewhere", "it offers a Windows app, but not on GitHub's release page",
                "0 files released on GitHub; the button leads to another page")


def borrowed_name(f: Facts) -> Sign | None:
    """It has the name of a much better-known project that belongs to somebody else."""
    if f.forked_from or f.twin_stars < KNOWN_STARS or f.twin_stars < 10 * max(f.stars, 1):
        return None
    return Sign("borrowed_name", "a much better-known project has the same name",
                f"{f.twin} has {f.twin_stars:,} stars, this one has {f.stars:,}")


def stars_no_forks(f: Facts) -> Sign | None:
    """Many stars, but not one person made a copy to work on. Stars can be bought."""
    if f.stars < STARS_WORTH_FAKING or f.forks:
        return None
    return Sign("stars_no_forks", "many stars, but nobody has ever made a copy to work on",
                f"{f.stars:,} stars, 0 forks")


def new_owner(f: Facts) -> Sign | None:
    if f.owner_days() >= NEW_OWNER_DAYS:
        return None
    return Sign("new_owner", "the account behind it is brand new", f"opened {f.owner_created_at[:10]}, "
                f"{f.owner_days()} days before this check")


CHECKS: tuple[Callable[[Facts], Sign | None], ...] = (
    paste_command, hidden_page, false_badge, installer_elsewhere, borrowed_name, stars_no_forks, new_owner)
NAMES = tuple(c.__name__ for c in CHECKS)


def find_signs(f: Facts) -> list[Sign]:
    return [s for check in CHECKS if (s := check(f))]
