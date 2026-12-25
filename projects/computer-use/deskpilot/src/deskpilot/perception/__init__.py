"""Perception = screen + accessibility elements + marks, timed, as one Observation."""
from __future__ import annotations

import time

from ..act import winapi
from ..types import Observation
from .elements import Elements, NoElements, WindowsUIA, default_elements
from .marks import draw_marks
from .screen import ChangeGate, MssScreen, Screen


class Perceiver:
    def __init__(self, screen: Screen, elements: Elements, vision: bool = True, image_width: int = 1280) -> None:
        self.screen, self.elements, self.vision, self.image_width = screen, elements, vision, image_width
        self.gate = ChangeGate()
        self.last_image = None                        # the latest full-resolution capture (for --record)

    def observe(self) -> Observation:
        t = {}
        s = time.perf_counter()
        img = self.last_image = self.screen.grab()
        t["capture"] = (time.perf_counter() - s) * 1000
        s = time.perf_counter()
        window, elements = self.elements.read()
        t["elements"] = (time.perf_counter() - s) * 1000
        png, width, height, scale = None, img.width, img.height, 1.0
        if self.vision:
            s = time.perf_counter()
            png, (width, height) = draw_marks(img, elements, max_width=self.image_width)
            scale = img.width / width
            t["marks"] = (time.perf_counter() - s) * 1000
        self.gate.changed(img)                        # the baseline later changes are measured against
        return Observation(window, elements, width, height, png, scale, winapi.foreground(), t)

    def settle(self, max_s: float = 2.5) -> float:
        return self.gate.settle(self.screen, max_s=max_s)

    def screen_changed(self) -> bool:
        self.last_image = self.screen.grab()
        return self.gate.changed(self.last_image)


__all__ = ["ChangeGate", "Elements", "MssScreen", "NoElements", "Perceiver", "Screen", "WindowsUIA",
           "default_elements", "draw_marks"]
