"""Change one line in a big program: how long until the compiler says it is still fine? Blood against Rust.

    python3 bench.py 50x20 200x55 500x110      files x functions in each file
"""
from __future__ import annotations

import statistics
import subprocess
import sys
import time
from pathlib import Path

CHECK = {"blood": ["blood", "check"], "rust": ["cargo", "check", "-q", "--offline"]}
LINES_PER_FUNCTION = 9


def function(file: int, number: int, end: str) -> str:
    """One made-up function that calls the one before it. Rust ends its lines with ";", Blood does not."""
    call = f"step_{file}_{number - 1}(a)" if number else "x"
    return (
        f"pub fn step_{file}_{number}(x: u64) -> u64 {{\n"
        f"    let a = x / 3 + {number + 1}{end}\n"
        f"    let b = a % 97 + {file + 1}{end}\n"
        f"    let c = if b > 50 {{ a }} else {{ b }}{end}\n"
        f"    let d = {call}{end}\n"
        f"    let e = c / 2 + d / 2{end}\n"
        "    if e > a { e - a } else { a - e }\n}\n\n"
    )


def make(language: str, files: int, functions: int) -> tuple[Path, Path]:
    """Write the program. Returns its folder and the file we will change."""
    name = f"p{language}{files}"
    folder, last = Path.home() / name, functions - 1
    if language == "rust":
        subprocess.run(["cargo", "new", "-q", "--vcs", "none", str(folder)], check=True)
        source, suffix, end, head = folder / "src", "rs", ";", ""
        start = "".join(f"mod m{f};\n" for f in range(files)) + "fn main() {\n    let mut t: u64 = 0;\n"
        calls = "".join(f"    t = t / 2 + m{f}::step_{f}_{last}({f});\n" for f in range(files))
        finish = '    println!("{t}");\n}\n'
    else:
        subprocess.run(["blood", "new", str(folder)], check=True, capture_output=True)
        source, suffix, end, head = folder, "blood", "", "namespace {name}.m{file}\n\n"
        start = (f"namespace {name}\n\npub fn main() needs {{ std.sys.Stdio }} fails {{ std.sys.IoError }} {{\n"
                 "    let t: u64 = 0\n")
        calls = "".join(f"    t = t / 2 + {name}.m{f}.step_{f}_{last}({f})\n" for f in range(files))
        finish = '    std.sys.Stdio.write_out("${t}\\n")?\n}\n'
    for f in range(files):
        text = "".join(function(f, n, end) for n in range(functions))
        (source / f"m{f}.{suffix}").write_text(head.format(name=name, file=f) + text)
    (source / f"main.{suffix}").write_text(start + calls + finish)
    return folder, source / f"m{files // 2}.{suffix}"


def check(language: str, folder: Path) -> tuple[float, bool]:
    start = time.perf_counter()
    done = subprocess.run(CHECK[language], cwd=folder, capture_output=True)
    return time.perf_counter() - start, done.returncode == 0


def main() -> None:
    for size in sys.argv[1:] or ["50x20"]:
        files, functions = map(int, size.split("x"))
        for language in CHECK:
            folder, target = make(language, files, functions)
            first, fine = check(language, folder)
            if not fine:
                raise SystemExit(f"{language}: the made-up program does not pass its first check")
            text, times = target.read_text(), []
            for change in range(7):
                target.write_text(text.replace("% 97", f"% {101 + change}", 1))
                seconds, fine = check(language, folder)
                assert fine
                times.append(seconds)
            target.write_text(text.replace("x / 3", '"oops" / 3', 1))
            _, missed = check(language, folder)
            print(f"{language:<6}{files * functions * LINES_PER_FUNCTION:>8,} lines: first check {first:.2f} s, "
                  f"after a one-line change {statistics.median(times):.3f} s "
                  f"({min(times):.3f} to {max(times):.3f}), planted error {'MISSED' if missed else 'found'}",
                  flush=True)


if __name__ == "__main__":
    main()
