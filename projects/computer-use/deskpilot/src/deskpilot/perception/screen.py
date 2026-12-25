"""Seeing the screen: fast capture, and a change gate that knows when the screen changed or settled."""
from __future__ import annotations

import time
from typing import Protocol

from PIL import Image, ImageChops, ImageStat


class Screen(Protocol):
    def grab(self) -> Image.Image: ...


class MssScreen:
    """The primary monitor via mss (DirectX-free BitBlt on Windows; ~10-30 ms for 1080p)."""

    def __init__(self, monitor: int = 1) -> None:
        import mss  # lazy: tests and CI never need a display

        self._mss = mss.mss()
        self.monitor = self._mss.monitors[monitor]

    def grab(self) -> Image.Image:
        shot = self._mss.grab(self.monitor)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


class ChangeGate:
    """Compares tiny grayscale thumbnails. Cheap enough to run every 50 ms."""

    def __init__(self, threshold: float = 1.5, size: tuple[int, int] = (96, 54)) -> None:
        self.threshold = threshold          # mean absolute difference, 0-255 scale
        self.size = size
        self._last: Image.Image | None = None
        self.last_diff: float | None = None  # the last change score, for the trace

    def thumb(self, img: Image.Image) -> Image.Image:
        return img.convert("L").resize(self.size, Image.BILINEAR)

    def difference(self, a: Image.Image, b: Image.Image) -> float:
        return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]

    def changed(self, img: Image.Image) -> bool:
        t = self.thumb(img)
        self.last_diff = None if self._last is None else self.difference(t, self._last)
        moved = self.last_diff is None or self.last_diff > self.threshold
        self._last = t
        return moved

    def settle(self, screen: Screen, max_s: float = 2.5, quiet_frames: int = 2, poll_s: float = 0.05) -> float:
        """Wait until the screen stops changing (a page load, an animation). Returns seconds waited."""
        start = time.perf_counter()
        prev = self.thumb(screen.grab())
        quiet = 0
        while time.perf_counter() - start < max_s:
            time.sleep(poll_s)
            cur = self.thumb(screen.grab())
            quiet = quiet + 1 if self.difference(cur, prev) <= self.threshold else 0
            prev = cur
            if quiet >= quiet_frames:
                break
        self._last = prev
        return time.perf_counter() - start
