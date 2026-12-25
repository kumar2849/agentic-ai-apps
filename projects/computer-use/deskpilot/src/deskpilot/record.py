"""`--record DIR`: keep what the agent saw, so a run can be replayed, debugged or explained frame by frame.

Only the window the agent works in is saved, cropped out of the screen capture; the rest of the desktop never is.
The folder gets one PNG per frame and frames.jsonl, one row per frame:

    {"t_ms": 812.4, "frame": "0001.png", "kind": "observe", "turn": 1, "rect": [l, t, r, b],
     "elements": [{"id": 4, "role": "Button", "name": "Seven", "box": [l, t, r, b], "focused": false}, ...]}

`t_ms` is on the trace's clock, so frames line up with the trace's events. `box` is relative to the crop. Frames
are written by a background thread, so recording does not slow the agent down.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from .act import winapi
from .types import Observation

Rect = tuple[int, int, int, int]


class NoRecorder:
    def observed(self, obs: Observation, image: Image.Image | None, turn: int) -> None:
        pass

    def acted(self, command: str, image: Image.Image | None, turn: int) -> None:
        pass

    def close(self) -> None:
        pass


class Recorder(NoRecorder):
    def __init__(self, folder: Path, clock: Callable[[], float], grab: Callable[[], Image.Image],
                 rect_of: Callable[[int], Rect | None] = winapi.window_rect) -> None:
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.clock, self.grab, self.rect_of = clock, grab, rect_of
        self.rect: Rect | None = None
        self.count = 0
        self._pool = ThreadPoolExecutor(max_workers=1)

    def observed(self, obs: Observation, image: Image.Image | None, turn: int) -> None:
        image = image or self.grab()
        self.rect = self._clip(self.rect_of(obs.hwnd), image) or (0, 0, image.width, image.height)
        left, top, right, bottom = self.rect
        elements = [{"id": e.id, "role": e.role, "name": e.name, "focused": e.focused,
                     "box": [e.left - left, e.top - top, e.right - left, e.bottom - top]}
                    for e in obs.elements if e.right > left and e.left < right and e.bottom > top and e.top < bottom]
        self._save(image, {"kind": "observe", "turn": turn, "window": obs.window, "elements": elements})

    def acted(self, command: str, image: Image.Image | None, turn: int) -> None:
        image = image or self.grab()
        if self.rect is None:
            self.rect = (0, 0, image.width, image.height)
        self._save(image, {"kind": "action", "turn": turn, "command": command})

    def close(self) -> None:
        self._pool.shutdown(wait=True)

    def _save(self, image: Image.Image, row: dict) -> None:
        self.count += 1
        name = f"{self.count:04d}.png"
        crop = image.crop(self.rect)
        row = {"t_ms": round(self.clock(), 1), "frame": name, "rect": list(self.rect), **row}
        self._pool.submit(self._write, crop, name, row)

    def _write(self, crop: Image.Image, name: str, row: dict) -> None:
        crop.save(self.folder / name)
        with (self.folder / "frames.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    @staticmethod
    def _clip(rect: Rect | None, image: Image.Image) -> Rect | None:
        if rect is None:
            return None
        left, top = max(0, rect[0]), max(0, rect[1])
        right, bottom = min(image.width, rect[2]), min(image.height, rect[3])
        return (left, top, right, bottom) if right > left and bottom > top else None
