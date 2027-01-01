"""Two versions of a project in, the powers it gained out. Nothing here runs the code it looks at."""

from __future__ import annotations

import re
import subprocess
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from . import powers as P
from .scan import TOP, FileFacts, Use, scan

SKIP = {".venv", "venv", "node_modules", "__pycache__", ".git", "build", "dist", "site-packages", ".tox"}


@dataclass
class Gain:
    power: str
    file: str
    function: str
    use: Use
    why: str  # "new", "sensitive file", "new address", "new program"
    path: list[str] = field(default_factory=list)  # who reaches it, from the start of the program


def module_of(file: str) -> tuple[str, bool]:
    parts = list(PurePosixPath(file).with_suffix("").parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    is_package = bool(parts) and parts[-1] == "__init__"
    return ".".join(parts[:-1] if is_package else parts), is_package


class Project:
    """Facts for every Python file. Files whose text did not change are never read twice."""

    memory: dict[tuple[str, str], FileFacts] = {}

    def __init__(self, files: dict[str, str]):
        self.files = files
        self.facts: dict[str, FileFacts] = {}
        for file, text in files.items():
            if (file, text) not in self.memory:
                self.memory[file, text] = scan(text, *module_of(file))
            self.facts[file] = self.memory[file, text]

    @classmethod
    def on_disk(cls, root: Path) -> Project:
        listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.py")
        names = (
            [n for n in listed.split("\0") if n]
            if listed is not None
            else [
                p.relative_to(root).as_posix() for p in root.rglob("*.py") if not SKIP & set(p.relative_to(root).parts)
            ]
        )
        return cls({n: (root / n).read_text(encoding="utf-8", errors="replace") for n in names if (root / n).is_file()})

    @classmethod
    def at(cls, root: Path, ref: str, current: Project | None = None) -> Project:
        """The project as it was at a Git commit. Files that are the same now are not fetched again."""
        listed = _git(root, "ls-tree", "-r", "-z", "--name-only", ref)
        if listed is None:
            raise ValueError(f"Git does not know {ref!r} here. Commit once, or name another --base.")
        names = [n for n in listed.split("\0") if n.endswith(".py")]
        changed = set((_git(root, "diff", "--name-only", "-z", "--relative", ref, "--", "*.py") or "").split("\0"))
        have = current.files if current else {}
        return cls(
            {n: have[n] if n in have and n not in changed else _git(root, "show", f"{ref}:./{n}") or "" for n in names}
        )

    def packages(self) -> set[str]:
        return {p for facts in self.facts.values() for p in facts.packages} | self.own_names()

    def own_names(self) -> set[str]:
        """Names that belong to the project itself: importing them is not a new package."""
        return {part for f in self.files for part in PurePosixPath(f).with_suffix("").parts}

    def reached_from(self, file: str, function: str) -> list[str]:
        """The shortest chain of calls from a starting point to this function."""
        places = {}
        for f, facts in self.facts.items():
            module = module_of(f)[0]
            for name in facts.functions:
                places[f"{module}.{name}" if name != TOP else f"{module}:{TOP}"] = (f, name)
                if name.endswith(".__init__"):
                    places[f"{module}.{name[:-9]}"] = (f, name)
        callers: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for f, facts in self.facts.items():
            for name, fn in facts.functions.items():
                for call in fn.calls:
                    if call in places:
                        callers.setdefault(places[call], []).append((f, name))
        start, seen, queue = (file, function), {(file, function)}, deque([[(file, function)]])
        longest = [start]
        while queue:
            chain = queue.popleft()
            above = [c for c in callers.get(chain[-1], []) if c not in seen]
            if len(chain) > len(longest):
                longest = chain
            if not callers.get(chain[-1]) and len(chain) > 1:
                longest = chain
                break
            for c in above:
                seen.add(c)
                queue.append([*chain, c])
        return [name if name != TOP else PurePosixPath(f).name for f, name in reversed(longest)]


def _git(root: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, encoding="utf-8", errors="replace")
    return done.stdout if done.returncode == 0 else None


def _detail(use: Use) -> str:
    """What makes a second use of the same power worth a new question."""
    if use.power == P.NETWORK and (host := re.match(r"[a-z]+://([^/?#]+)", use.target)):
        return host[1].lower()
    if use.power == P.PROGRAMS:
        return use.target.split()[0] if use.target.split() else ""
    if use.power in (P.FILES_READ, P.FILES_WRITE, P.DELETE, P.SECRETS) and any(
        word in use.target.lower() for word in P.SENSITIVE
    ):
        return use.target
    return ""


WHY = {P.NETWORK: "new address", P.PROGRAMS: "new program"}


def gains(old: Project, new: Project) -> list[Gain]:
    key = lambda u: (u.power, u.what, u.target)  # noqa: E731
    before = Counter(key(u) for f in old.facts.values() for fn in f.functions.values() for u in fn.uses)
    after = Counter(key(u) for f in new.facts.values() for fn in f.functions.values() for u in fn.uses)
    found: list[Gain] = []
    known = old.packages() | new.own_names()
    for file, facts in new.facts.items():
        past = old.facts.get(file)
        if past is facts:
            continue
        past_uses = [u for fn in past.functions.values() for u in fn.uses] if past else []
        had, details = {u.power for u in past_uses}, {(u.power, _detail(u)) for u in past_uses}
        for name, fn in facts.functions.items():
            for use in fn.uses:
                if after[key(use)] <= before[key(use)]:
                    continue  # moved here from another place: the project could already do exactly this
                detail = _detail(use)
                if use.power not in had:
                    found.append(Gain(use.power, file, name, use, "new"))
                elif detail and (use.power, detail) not in details:
                    found.append(Gain(use.power, file, name, use, WHY.get(use.power, "sensitive name")))
        found += [
            Gain(P.PACKAGE, file, TOP, Use(P.PACKAGE, package, "", line), "new")
            for package, line in facts.packages.items()
            if package not in known
        ]
    unique: dict[tuple, Gain] = {}
    for gain in found:
        what = gain.use.what if gain.power == P.PACKAGE else _detail(gain.use)
        unique.setdefault((gain.power, "" if gain.power == P.PACKAGE else gain.file, gain.function, what), gain)
    for gain in unique.values():
        gain.path = new.reached_from(gain.file, gain.function)
    return list(unique.values())


def unreadable(old: Project, new: Project) -> list[str]:
    return [
        f"{file}: {facts.error}"
        for file, facts in new.facts.items()
        if facts.error and old.facts.get(file) is not facts
    ]
