"""What the model is told each turn: the grammar, the rules, the task, what already happened, and the screen."""
from __future__ import annotations

import base64

from ..types import Observation, StepResult

SYSTEM = """You operate a computer for the user. You see the active window as a numbered list of UI elements \
(and, when attached, a screenshot where each element carries its number).

Reply with commands only, one per line, nothing else:
  click <id> | double_click <id> | right_click <id>
  type <id> "<text>"      (click element <id>, then type; it does not clear the field: key ctrl+a first to replace)
  type "<text>"           (type into the focused element)
  key <combo>             (enter, tab, esc, ctrl+l, ctrl+s, alt+tab, win, ...)
  scroll up|down [count]
  open "<app name or URL>"
  click_xy <x> <y>        (only when the target has no element number)
  wait <seconds>
  ask "<question>"        (when you need the user; ends your turn)
  done "<one-line summary>"  (when the task is complete; ends the run)

Rules:
- Prefer element numbers over pixels. Numbers change between turns: use only the ones listed now.
- Write the shortest sequence that makes progress. You will see the screen again after your commands run.
- If the screen will change (a new window, a page load), stop after that command and wait for the next turn.
- Never invent elements. If what you need is not listed, scroll, open it, or ask.
- Write done on its own, in a reply where the screen you are shown already proves the task is complete.
- Pixel coordinates for click_xy are in the screenshot's own pixels."""


def history_text(history: list[StepResult], limit: int = 20) -> str:
    if not history:
        return "Nothing done yet."
    rows = [f"{h.command}  ->  {'ok' if h.ok else 'FAILED'}{(': ' + h.note) if h.note else ''}"
            for h in history[-limit:]]
    return "Done so far (oldest first):\n" + "\n".join(rows)


def build_messages(task: str, obs: Observation, history: list[StepResult], vision: bool,
                   feedback: str = "") -> list[dict]:
    text = f"Task: {task}\n\n{history_text(history)}\n\n{obs.text()}"
    if feedback:
        text += f"\n\nYour last reply had a problem: {feedback}"
    text += "\n\nYour commands:"
    if vision and obs.image_png:
        b64 = base64.b64encode(obs.image_png).decode()
        content: object = [{"type": "text", "text": text},
                           {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]
    else:
        content = text
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]
