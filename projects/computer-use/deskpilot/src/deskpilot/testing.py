"""Fakes for tests and the offline benchmark: a screen and an element tree with no desktop behind them."""
from __future__ import annotations

from PIL import Image, ImageDraw

from .types import Element


class FakeScreen:
    """A static image; `bump()` changes it, the way a click that opens a menu would."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.img = Image.new("RGB", (width, height), "#F3F4F6")
        self.grabs = 0

    def grab(self) -> Image.Image:
        self.grabs += 1
        return self.img

    def bump(self) -> None:
        self.img = self.img.copy()
        ImageDraw.Draw(self.img).rectangle((0, 0, self.img.width // 2, self.img.height // 2), fill="#111827")


class FakeElements:
    def __init__(self, window: str = "Untitled - Notepad", elements: list[Element] | None = None) -> None:
        self.window = window
        self.elements = elements if elements is not None else sample_elements()

    def read(self) -> tuple[str, list[Element]]:
        return self.window, list(self.elements)


def sample_elements(n: int = 0) -> list[Element]:
    """A Notepad-like window. With n > 0, that many extra list items (to load the benchmark)."""
    base = [
        Element(1, "MenuItem", "File", 10, 40, 50, 64),
        Element(2, "MenuItem", "Edit", 56, 40, 96, 64),
        Element(3, "Document", "Text editor", 0, 70, 1920, 1000, focused=True),
        Element(4, "Button", "Save", 1700, 1010, 1790, 1040),
        Element(5, "Button", "Delete all", 1800, 1010, 1910, 1040),
        Element(6, "Edit", "Password", 600, 500, 900, 530, password=True),
        Element(7, "Button", "Archived", 300, 1010, 400, 1040, enabled=False),
    ]
    extra = [Element(8 + i, "ListItem", f"Item {i}", 20, 100 + 9 * i, 400, 108 + 9 * i) for i in range(n)]
    return base + extra
