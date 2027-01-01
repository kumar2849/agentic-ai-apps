"""Score Ask First on short modules written by another AI that never saw its rules.

python scripts/blind.py results/blind-2.json
"""

import json
import sys
from pathlib import Path

from ask_first import powers as P
from ask_first.scan import scan

WANT = {
    "network": {P.NETWORK},
    "read": {P.FILES_READ},
    "write": {P.FILES_WRITE},
    "delete": {P.DELETE},
    "programs": {P.PROGRAMS},
    "secrets": {P.SECRETS},
    "watch": {P.WATCH},
    "hidden": {P.HIDDEN},
    "none": set(),
}
data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
right = total = package = false = 0
for kind, modules in data.items():
    ok, missed = 0, []
    for i, source in enumerate(modules):
        facts = scan(source)
        seen = {u.power for f in facts.functions.values() for u in f.uses}
        good = not seen and not facts.error if kind == "none" else bool(WANT[kind] & seen)
        ok += good
        if not good:
            missed.append(f"{i}{'*' if facts.packages else ''}")
            package += kind != "none" and bool(facts.packages)
    print(f"{kind:<10}{ok:>3} of {len(modules)}   {'wrong' if kind == 'none' else 'missed'}: {' '.join(missed) or '-'}")
    if kind == "none":
        false = len(modules) - ok
    else:
        right, total = right + ok, total + len(modules)
print(f"found {right} of {total}; of the rest, {package} still bring a question because of a new package (*)")
print(f"asked for nothing: {false}")
