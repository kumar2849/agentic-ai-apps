"""Plain data shared by every layer. No platform code here, so the whole agent loop is testable headless."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Element:
    """One thing on screen the agent can act on, from the OS accessibility tree."""
    id: int
    role: str                      # Button, Edit, Hyperlink, MenuItem, ...
    name: str
    left: int
    top: int
    right: int
    bottom: int
    enabled: bool = True
    focused: bool = False
    password: bool = False
    value: str = ""

    @property
    def center(self) -> tuple[int, int]:
        return (self.left + self.right) // 2, (self.top + self.bottom) // 2

    def line(self) -> str:
        flags = "".join(f" [{f}]" for f, on in (("focused", self.focused), ("disabled", not self.enabled),
                                                   ("password", self.password)) if on)
        value = f" value={self.value[:40]!r}" if self.value and not self.password else ""
        return f"[{self.id}] {self.role} {self.name[:70]!r}{value}{flags}"


@dataclass
class Observation:
    """What the agent sees in one turn."""
    window: str
    elements: list[Element]
    width: int                              # the coordinate space the model sees (the screenshot it is sent)
    height: int
    image_png: bytes | None = None          # screenshot with numbered marks, for vision models
    scale: float = 1.0                      # real screen pixels per model pixel (screenshots are downscaled)
    hwnd: int = 0                           # the active window's handle, to give focus back after a prompt
    timings_ms: dict[str, float] = field(default_factory=dict)

    def element(self, element_id: int) -> Element | None:
        return next((e for e in self.elements if e.id == element_id), None)

    def text(self) -> str:
        rows = "\n".join(e.line() for e in self.elements) or "(no accessible elements found)"
        return f"Active window: {self.window!r}\nScreenshot: {self.width}x{self.height} pixels\nElements:\n{rows}"


class Verdict(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    BLOCK = "block"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str = ""


@dataclass
class StepResult:
    command: str
    verdict: str
    ok: bool
    note: str = ""
    ms: float = 0.0
