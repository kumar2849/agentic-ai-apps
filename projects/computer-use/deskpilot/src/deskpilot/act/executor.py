"""Turning a checked command into real mouse and keyboard events."""
from __future__ import annotations

import subprocess
import sys
import time
import webbrowser
from typing import Protocol

from ..commands import Command
from ..types import Observation

URL_PREFIXES = ("http://", "https://", "www.")
# `type <id>` clicks the element first. On these roles that click presses something (a Calculator digit, a tab,
# a menu), so the typed text lands somewhere the model did not mean. Refuse and say what to write instead.
NO_TEXT_ROLES = {"Button", "SplitButton", "CheckBox", "RadioButton", "MenuItem", "TabItem", "Hyperlink", "Slider"}


class ExecutionError(RuntimeError):
    pass


class Executor(Protocol):
    def run(self, cmd: Command, obs: Observation) -> str: ...


def target_point(cmd: Command, obs: Observation) -> tuple[int, int]:
    """Screen pixel for a command: an element's centre, or a model pixel scaled back to the real screen."""
    if cmd.target is not None:
        el = obs.element(cmd.target)
        if el is None:
            raise ExecutionError(f"element {cmd.target} is not on screen")
        if cmd.verb == "type" and el.role in NO_TEXT_ROLES:
            raise ExecutionError(f"element {el.id} is a {el.role} ({el.name!r}), which does not take text. "
                                 f"To press it, click {el.id}. To type into the window, write type \"text\" "
                                 f"with no id")
        return el.center
    if cmd.x is not None and cmd.y is not None:
        return round(cmd.x * obs.scale), round(cmd.y * obs.scale)
    raise ExecutionError(f"{cmd.verb} has no target")


class DryRunExecutor:
    """Prints what it would do. Nothing touches the desktop."""

    def __init__(self) -> None:
        self.done: list[str] = []

    def run(self, cmd: Command, obs: Observation) -> str:
        where = ""
        if cmd.target is not None or cmd.verb == "click_xy":
            x, y = target_point(cmd, obs)
            where = f" at {x},{y}"
        note = f"dry run: {cmd.describe()}{where}"
        self.done.append(note)
        return note


class DesktopExecutor:
    def __init__(self, type_delay_s: float = 0.0, on_action=None) -> None:
        from pynput import keyboard, mouse  # lazy: needs a desktop session

        self.kb = keyboard.Controller()
        self.mouse = mouse.Controller()
        self.Key = keyboard.Key
        self.Button = mouse.Button
        self.type_delay_s = type_delay_s
        self.on_action = on_action or (lambda: None)       # tells the override watcher "this input is mine"

    # ------------------------------------------------------------------ public

    def run(self, cmd: Command, obs: Observation) -> str:
        self.on_action()
        verb = cmd.verb
        if verb in {"click", "right_click", "double_click", "click_xy"}:
            x, y = target_point(cmd, obs)
            button = self.Button.right if verb == "right_click" else self.Button.left
            self._click(x, y, button, 2 if verb == "double_click" else 1)
            return f"clicked {x},{y}"
        if verb == "type":
            if cmd.target is not None:
                x, y = target_point(cmd, obs)
                self._click(x, y, self.Button.left, 1)
                time.sleep(0.08)
            self._type(cmd.text or "")
            return f"typed {len(cmd.text or '')} characters"
        if verb == "key":
            self._combo(cmd.text or "")
            return f"pressed {cmd.text}"
        if verb == "scroll":
            steps = int(cmd.amount or 3)
            self.mouse.scroll(0, steps if cmd.text == "up" else -steps)
            return f"scrolled {cmd.text} {steps}"
        if verb == "open":
            return self._open(cmd.text or "")
        if verb == "wait":
            time.sleep(cmd.amount or 1.0)
            return f"waited {cmd.amount}s"
        raise ExecutionError(f"{verb} is not an action")

    # ------------------------------------------------------------------ parts

    def _click(self, x: int, y: int, button, count: int) -> None:
        self.on_action()
        self.mouse.position = (x, y)
        time.sleep(0.03)                                     # let hover state land before the press
        self.mouse.click(button, count)

    def _type(self, text: str) -> None:
        self.on_action()
        if self.type_delay_s <= 0:
            self.kb.type(text)
            return
        for ch in text:
            self.kb.type(ch)
            time.sleep(self.type_delay_s)

    def _key(self, name: str):
        aliases = {"win": "cmd", "windows": "cmd", "super": "cmd", "control": "ctrl", "return": "enter",
                   "escape": "esc", "del": "delete", "pgup": "page_up", "pgdn": "page_down", "pageup": "page_up",
                   "pagedown": "page_down", "ins": "insert"}
        name = aliases.get(name, name)
        if len(name) == 1:
            return name
        try:
            return getattr(self.Key, name)
        except AttributeError:
            raise ExecutionError(f"unknown key {name!r}") from None

    def _combo(self, combo: str) -> None:
        self.on_action()
        keys = [self._key(k) for k in combo.split("+")]
        for k in keys:
            self.kb.press(k)
        for k in reversed(keys):
            self.kb.release(k)

    def _open(self, what: str) -> str:
        if what.lower().startswith(URL_PREFIXES):
            webbrowser.open(what if "://" in what else "https://" + what)
            return f"opened {what} in the browser"
        if sys.platform == "win32":                           # the Start menu finds apps by their display name
            self._combo("cmd")
            time.sleep(0.6)
            self._type(what)
            time.sleep(0.8)
            self._combo("enter")
            return f"launched {what!r} from Start"
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-a", what])
        else:
            subprocess.Popen([what])
        return f"launched {what!r}"
