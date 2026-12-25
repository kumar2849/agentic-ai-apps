"""The catalogue: validate every project against the standard, and keep the README table in step.

    python scripts/catalog.py                         rewrite the README table from catalog.toml
    python scripts/catalog.py --check                 fail on a broken project or a stale README (CI runs this)
    python scripts/catalog.py --matrix                JSON list of projects, for the CI test matrix
    python scripts/catalog.py --matrix --changed-since origin/main    only projects a change touched
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
START, END = "<!-- catalog:start -->", "<!-- catalog:end -->"
REQUIRED_FILES = ("README.md", "BUILD_IT_YOURSELF.md", "pyproject.toml")
REQUIRED_FIELDS = ("id", "title", "category", "path", "summary", "level", "platforms", "tags", "added")
LEVELS = ("beginner", "intermediate", "advanced")
PLACEHOLDERS = ("{{title}}", "{{id}}", "{{package}}", "{{summary}}", "{{category}}")
SHARED = ("scripts/", ".github/", "templates/", "catalog.toml")     # a change here retests every project


def load() -> dict:
    return tomllib.loads((ROOT / "catalog.toml").read_text(encoding="utf-8"))


def problems(cat: dict) -> list[str]:
    out = []
    categories = {c["id"] for c in cat.get("category", [])}
    seen = set()
    for p in cat.get("project", []):
        pid = p.get("id", "?")
        out += [f"{pid}: missing field {f!r}" for f in REQUIRED_FIELDS if f not in p]
        if pid in seen:
            out.append(f"{pid}: duplicate id")
        seen.add(pid)
        if p.get("category") not in categories:
            out.append(f"{pid}: unknown category {p.get('category')!r}")
        if p.get("level") not in LEVELS:
            out.append(f"{pid}: level must be one of {LEVELS}")
        expected = f"projects/{p.get('category')}/{pid}"
        if p.get("path") != expected:
            out.append(f"{pid}: path must be {expected}")
        folder = ROOT / p.get("path", "")
        if not folder.is_dir():
            out.append(f"{pid}: folder {p.get('path')} does not exist")
            continue
        out += [f"{pid}: missing {f}" for f in REQUIRED_FILES if not (folder / f).is_file()]
        if not list((folder / "tests").glob("test_*.py")):
            out.append(f"{pid}: no tests/test_*.py")
        for f in folder.rglob("*"):
            if f.is_file() and f.suffix in {".md", ".py", ".toml"} and ".venv" not in f.parts:
                text = f.read_text(encoding="utf-8", errors="ignore")
                if any(token in text for token in PLACEHOLDERS) or "TEMPLATE:" in text:
                    out.append(f"{pid}: template text left in {f.relative_to(folder)}")
                    break
    return out


def table(cat: dict) -> str:
    projects = cat.get("project", [])
    rows = [f"**{len(projects)} project{'s' if len(projects) != 1 else ''}** so far.", ""]
    for c in cat.get("category", []):
        mine = sorted((p for p in projects if p["category"] == c["id"]), key=lambda p: p["title"].lower())
        if not mine:
            continue
        rows += [f"### {c['title']}", "", c["summary"], "", "| Project | What it does | Level | Runs on |",
                 "|---|---|---|---|"]
        rows += [f"| [{p['title']}]({p['path']}) | {p['summary']} | {p['level']} | {', '.join(p['platforms'])} |"
                 for p in mine]
        rows.append("")
    return "\n".join(rows).rstrip() + "\n"


def render(text: str, cat: dict) -> str:
    if START not in text or END not in text:
        raise SystemExit(f"README.md needs the markers {START} and {END}")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{table(cat)}{END}{tail}"


def matrix(cat: dict, changed_since: str | None) -> list[dict]:
    projects = [{"id": p["id"], "path": p["path"]} for p in cat.get("project", [])]
    if not changed_since:
        return projects
    diff = subprocess.run(["git", "diff", "--name-only", changed_since, "HEAD"], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout.split()
    if any(f.startswith(SHARED) for f in diff):
        return projects
    return [p for p in projects if any(f.startswith(p["path"] + "/") for f in diff)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--matrix", action="store_true")
    ap.add_argument("--changed-since")
    args = ap.parse_args()
    cat = load()
    if args.matrix:
        print(json.dumps(matrix(cat, args.changed_since)))
        return 0
    found = problems(cat)
    for line in found:
        print(f"  {line}", file=sys.stderr)
    current = README.read_text(encoding="utf-8")
    wanted = render(current, cat)
    if args.check:
        if wanted != current:
            print("  README.md table is stale: run python scripts/catalog.py", file=sys.stderr)
            return 1
        return 1 if found else 0
    if wanted != current:
        README.write_text(wanted, encoding="utf-8", newline="\n")
        print("README.md table updated")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
