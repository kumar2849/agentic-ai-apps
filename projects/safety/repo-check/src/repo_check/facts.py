"""Everything the rules may look at, in one plain record.

A record can be saved and judged again later, long after GitHub has deleted the project. That is what makes the
evaluation repeatable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass
class Page:
    """A web page the project sends people to, as text. Nothing on it was run."""
    url: str
    text: str = ""                  # the visible words, plus the words its own scripts would write
    scrambled: int = 0              # length of a coded block that the page only unlocks in your browser


@dataclass
class Facts:
    name: str                       # owner/project
    taken_at: str                   # ISO time; ages are counted from here, not from "now"
    created_at: str
    owner_created_at: str
    stars: int
    forks: int
    releases: int = 0               # files offered through GitHub's own release page
    forked_from: str = ""
    description: str = ""
    readme: str = ""
    page: Page | None = None
    twin: str = ""                  # the best-known project with the same name, under another owner
    twin_stars: int = 0
    notes: list[str] = field(default_factory=list)      # what could not be read

    @property
    def owner(self) -> str:
        return self.name.split("/")[0]

    @property
    def project(self) -> str:
        return self.name.split("/")[1]

    def owner_days(self) -> int:
        """How old the account was when we looked."""
        return (_time(self.taken_at) - _time(self.owner_created_at)).days

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Facts:
        d = dict(d)
        d["page"] = Page(**d["page"]) if d.get("page") else None
        return cls(**d)


def _time(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc)
