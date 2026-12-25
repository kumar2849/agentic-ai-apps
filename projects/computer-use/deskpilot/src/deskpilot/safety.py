"""The safety gate: every command is judged the moment its line arrives, before anything touches the desktop.

Three outcomes: allow, confirm (a person must say yes), block. The rules are deterministic and fast (microseconds),
so safety never waits for a model. Policy `risky` (default) confirms risky actions; `all` confirms every action;
`none` confirms nothing and still blocks what is always blocked.
"""
from __future__ import annotations

import re

from .commands import Command
from .types import Decision, Element, Observation, Verdict

RISKY_WORDS = re.compile(
    r"\b(delete|remove|erase|format|reset|uninstall|send|submit|pay|buy|purchase|checkout|order|transfer|"
    r"publish|post|share|sign ?out|log ?out|confirm|approve|accept|install|discard|overwrite|replace)\b", re.I)
SHELL_WINDOWS = re.compile(r"powershell|command prompt|cmd\.exe|terminal|bash|wsl|windows terminal", re.I)
POWER_TOOLS = re.compile(r"^(cmd|powershell|pwsh|wt|terminal|regedit|diskpart|bash)\b", re.I)
SECRET_TEXT = re.compile(r"(password|passwd|api[_-]?key|secret|token)\s*[:=]|-----BEGIN [A-Z ]*PRIVATE KEY", re.I)
ALWAYS_BLOCKED_KEYS = {"shift+delete", "ctrl+alt+delete", "win+l", "win+x"}
CONFIRM_KEYS = {"alt+f4", "ctrl+w", "ctrl+shift+w", "ctrl+q", "delete"}
POLICIES = {"risky", "all", "none"}


class SafetyGate:
    def __init__(self, policy: str = "risky", allow_shell: bool = False) -> None:
        if policy not in POLICIES:
            raise ValueError(f"policy must be one of {sorted(POLICIES)}")
        self.policy = policy
        self.allow_shell = allow_shell

    def judge(self, cmd: Command, obs: Observation) -> Decision:
        blocked = self._blocked(cmd, obs)
        if blocked:
            return Decision(Verdict.BLOCK, blocked)
        if cmd.terminal or cmd.verb == "wait":
            return Decision(Verdict.ALLOW)
        if self.policy == "all":
            return Decision(Verdict.CONFIRM, "policy: confirm every action")
        risk = self._risk(cmd, obs)
        if risk and self.policy == "risky":
            return Decision(Verdict.CONFIRM, risk)
        return Decision(Verdict.ALLOW, risk or "")

    # ------------------------------------------------------------------ rules

    def _blocked(self, cmd: Command, obs: Observation) -> str:
        target = obs.element(cmd.target) if cmd.target is not None else None
        if cmd.target is not None and target is None:
            return f"element {cmd.target} is not on screen now"
        if target is not None and not target.enabled and cmd.verb in {"click", "double_click", "type"}:
            return f"element {target.id} is disabled"
        if cmd.verb == "key" and cmd.text in ALWAYS_BLOCKED_KEYS:
            return f"key {cmd.text} is never sent"
        if cmd.verb == "type" and cmd.text and SECRET_TEXT.search(cmd.text):
            return "the text looks like a secret; type secrets yourself"
        if cmd.verb == "type" and self._target_is_password(target, obs):
            return "typing into a password field is left to you"
        if cmd.verb == "click_xy" and not (0 <= (cmd.x or -1) < obs.width and 0 <= (cmd.y or -1) < obs.height):
            return f"pixel {cmd.x},{cmd.y} is off screen"
        return ""

    def _risk(self, cmd: Command, obs: Observation) -> str:
        target = obs.element(cmd.target) if cmd.target is not None else None
        if cmd.verb in {"click", "double_click"} and target and RISKY_WORDS.search(target.name):
            return f"clicks {target.role} {target.name!r}"
        if cmd.verb == "click_xy":
            return "pixel click: no element to check what it hits"
        if cmd.verb == "key" and cmd.text in CONFIRM_KEYS:
            return f"key {cmd.text} can close or delete"
        if cmd.verb in {"type", "key"} and SHELL_WINDOWS.search(obs.window) and not self.allow_shell:
            return "typing into a shell window runs commands"
        if cmd.verb == "open" and cmd.text and POWER_TOOLS.match(cmd.text):
            return f"opens {cmd.text}"
        return ""

    @staticmethod
    def _target_is_password(target: Element | None, obs: Observation) -> bool:
        if target is not None:
            return target.password
        focused = next((e for e in obs.elements if e.focused), None)
        return bool(focused and focused.password)
