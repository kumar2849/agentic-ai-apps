from __future__ import annotations

from . import powers as P
from .compare import Gain, Project
from .scan import TOP


def place(gain: Gain) -> str:
    return f"{gain.file}:{gain.use.line}"


def what(gain: Gain) -> str:
    text = gain.use.what + (f' "{gain.use.target}"' if gain.use.target else "")
    return text + (f"   ({gain.why})" if gain.why != "new" else "")


def as_text(found: list[Gain], broken: list[str]) -> str:
    if not found and not broken:
        return "\n  No new powers found in this change.\n"
    powers = list(dict.fromkeys(g.power for g in found))
    lines = [
        "",
        f"  This change wants {len(powers)} new {'power' if len(powers) == 1 else 'powers'}:" if powers else "",
    ]
    for power in powers:
        lines += ["", f"  ● {power.upper()}"]
        for gain in (g for g in found if g.power == power):
            lines.append(f"      {place(gain)}  {what(gain)}")
            if len(gain.path) > 1:
                lines.append("      reached by: " + " → ".join(gain.path))
    lines += ["", *(f"  ? {b}" for b in broken)] if broken else []
    return "\n".join([*lines, "", "  Did you ask for this? If not, do not accept the change.", ""])


def as_question(found: list[Gain], broken: list[str]) -> str:
    """One short text for a permission prompt."""
    lines = [f"- {g.power}: {what(g)} at {place(g)}" for g in found[:6]] + [f"- {b}" for b in broken]
    more = [f"- and {len(found) - 6} more"] if len(found) > 6 else []
    return "\n".join(["Ask First: this edit gives the program new powers.", *lines, *more, "Did you ask for this?"])


def as_list(project: Project) -> str:
    """Everything the project can do today."""
    lines = [""]
    rows = [
        (u.power, file, name, u)
        for file, facts in project.facts.items()
        for name, fn in facts.functions.items()
        for u in fn.uses
    ]
    for power in dict.fromkeys(r[0] for r in sorted(rows, key=lambda r: r[0])):
        mine = [r for r in rows if r[0] == power]
        lines.append(f"  ● {power.upper()}  ({len(mine)})")
        lines += [
            f"      {file}:{u.line}  {u.what}"
            + (f' "{u.target}"' if u.target else "")
            + (f"  in {name}" if name != TOP else "")
            for _, file, name, u in mine[:8]
        ]
        lines += [f"      ... and {len(mine) - 8} more"] if len(mine) > 8 else []
    packages = sorted({p for facts in project.facts.values() for p in facts.packages} - project.own_names())
    return "\n".join(
        [*lines, f"  ● {P.PACKAGE.upper().replace('A NEW PACKAGE', 'PACKAGES')}  {', '.join(packages) or 'none'}", ""]
    )
