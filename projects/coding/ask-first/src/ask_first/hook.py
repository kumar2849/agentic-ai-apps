"""Claude Code asks this before it saves a Python file. New power: the person decides. Nothing new: it stays silent."""

from __future__ import annotations

import json
from pathlib import Path

from .compare import Project, gains, unreadable
from .show import as_question


def after_edit(tool: str, data: dict, before: str) -> str:
    if tool == "Write":
        return data.get("content", "")
    old, new = data.get("old_string", ""), data.get("new_string", "")
    return before.replace(old, new) if data.get("replace_all") else before.replace(old, new, 1)


def answer(event: dict) -> str:
    """The text to print for Claude Code. Empty text means: no opinion, carry on as usual."""
    tool, data = event.get("tool_name", ""), event.get("tool_input", {})
    file = Path(data.get("file_path", ""))
    if tool not in ("Write", "Edit") or file.suffix != ".py":
        return ""
    root = Path(event.get("cwd") or ".").resolve()
    try:
        name = file.resolve().relative_to(root).as_posix()
    except ValueError:
        root, name = file.parent, file.name
    before = file.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") if file.is_file() else ""
    old = Project.on_disk(root)
    new = Project({**old.files, name: after_edit(tool, data, before)})
    found, broken = gains(old, new), unreadable(old, new)
    if not found and not broken:
        return ""
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": as_question(found, broken),
            }
        }
    )
