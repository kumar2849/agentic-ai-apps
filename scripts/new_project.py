"""Start a new project from the template, already wired into the catalogue.

    python scripts/new_project.py rag hybrid-search --title "Hybrid Search" --summary "BM25 + vectors, explained"

Creates projects/<category>/<id>/ with a package, a passing smoke test, a README and a BUILD_IT_YOURSELF guide to
fill in, and appends the project to catalog.toml.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "project"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("category")
    ap.add_argument("id", help="kebab-case, e.g. hybrid-search")
    ap.add_argument("--title", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--level", default="intermediate", choices=["beginner", "intermediate", "advanced"])
    args = ap.parse_args()

    if not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", args.id):
        sys.exit("id must be kebab-case: lowercase letters, digits and dashes")
    catalog = tomllib.loads((ROOT / "catalog.toml").read_text(encoding="utf-8"))
    if args.category not in {c["id"] for c in catalog["category"]}:
        sys.exit(f"unknown category {args.category!r}: add a [[category]] to catalog.toml first")
    if args.id in {p["id"] for p in catalog.get("project", [])}:
        sys.exit(f"project id {args.id!r} already exists")
    dest = ROOT / "projects" / args.category / args.id
    if dest.exists():
        sys.exit(f"{dest} already exists")

    package = args.id.replace("-", "_")
    values = {"{{title}}": args.title, "{{id}}": args.id, "{{package}}": package, "{{summary}}": args.summary,
              "{{category}}": args.category}
    shutil.copytree(TEMPLATE, dest)
    (dest / "src" / "__package__").rename(dest / "src" / package)
    for f in dest.rglob("*"):
        if f.is_file():
            text = f.read_text(encoding="utf-8")
            for key, value in values.items():
                text = text.replace(key, value)
            f.write_text(text, encoding="utf-8", newline="\n")

    entry = (f'\n[[project]]\nid = "{args.id}"\ntitle = "{args.title}"\ncategory = "{args.category}"\n'
             f'path = "projects/{args.category}/{args.id}"\nsummary = "{args.summary}"\nlevel = "{args.level}"\n'
             f'platforms = ["windows", "macos", "linux"]\nmodels = ["openai-compatible"]\ntags = []\n'
             f'added = "{dt.date.today().isoformat()}"\n')
    with (ROOT / "catalog.toml").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(entry)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "catalog.py")], check=False)
    print(f"created {dest.relative_to(ROOT)}; next: write the code, the tests, the README and BUILD_IT_YOURSELF.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
