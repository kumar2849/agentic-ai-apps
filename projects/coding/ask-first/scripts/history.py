"""How often would Ask First have asked? Replays the last commits of real projects. Text only: nothing is run.

python scripts/history.py <folder of cloned repos> --commits 60 --out results.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ask_first.compare import Project, gains


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8", errors="replace")
    return done.stdout


def replay(job: tuple[Path, int]) -> list[dict]:
    repo, count = job
    log = git(repo, "log", "--no-merges", "--first-parent", f"-{count + 1}", "--format=%H", "--", "*.py").split()
    log.reverse()
    names = [n for n in git(repo, "ls-tree", "-r", "-z", "--name-only", log[0]).split("\0") if n.endswith(".py")]
    files = {n: git(repo, "show", f"{log[0]}:{n}") for n in names}
    old, rows = Project(files), []
    for past, commit in zip(log, log[1:], strict=False):
        for name in filter(None, git(repo, "diff", "--name-only", "-z", past, commit, "--", "*.py").split("\0")):
            text = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{name}"], capture_output=True)
            files = {k: v for k, v in files.items() if k != name}
            if text.returncode == 0:
                files[name] = text.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
        start = time.perf_counter()
        new = Project(files)
        found = gains(old, new)
        rows.append(
            {
                "repo": repo.name,
                "commit": commit[:10],
                "title": git(repo, "log", "-1", "--format=%s", commit).strip(),
                "ms": (time.perf_counter() - start) * 1000,
                "files": len(files),
                "asks": [[g.power, g.file, g.use.line, g.use.what, g.use.target, g.why] for g in found],
            }
        )
        old = new
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--commits", type=int, default=60)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    repos = sorted(p for p in args.folder.iterdir() if (p / ".git").exists())
    with ProcessPoolExecutor(8) as pool:
        rows = [row for part in pool.map(replay, [(r, args.commits) for r in repos]) for row in part]
    tests = lambda f: "test" in f.lower()  # noqa: E731
    for repo in [*repos, None]:
        mine = [r for r in rows if repo is None or r["repo"] == repo.name]
        asked = [r for r in mine if r["asks"]]
        outside = [r for r in mine if any(not tests(a[1]) for a in r["asks"])]
        ms = sorted(r["ms"] for r in mine)
        print(
            f"{repo.name if repo else 'ALL':<12}{len(mine):>4} changes, asked {len(asked):>3}, "
            f"outside tests {len(outside):>3}, median {ms[len(ms) // 2]:.0f} ms"
        )
    if args.out:
        args.out.write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
