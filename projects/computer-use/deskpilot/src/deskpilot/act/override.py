"""The user always wins. Move the mouse and the agent pauses; press Esc twice and it stops.

The agent's own clicks and key presses also reach the listeners, so the executor calls `mine()` before each input
and anything inside that short window is ignored.
"""
from __future__ import annotations

import threading
import time


class Override:
    def __init__(self, own_window_s: float = 0.35, resume_after_s: float = 1.5, move_px: int = 25) -> None:
        self.own_window_s, self.resume_after_s, self.move_px = own_window_s, resume_after_s, move_px
        self._own_until = 0.0
        self._last_user_input = 0.0
        self._esc_times: list[float] = []
        self._anchor: tuple[int, int] | None = None
        self.stopped = threading.Event()
        self._listeners: list = []

    # called by the executor before it injects input
    def mine(self) -> None:
        self._own_until = time.monotonic() + self.own_window_s
        self._anchor = None

    def _ours(self) -> bool:
        return time.monotonic() < self._own_until

    # listener callbacks (plain methods, so tests can call them directly)
    def on_move(self, x: int, y: int, *_) -> None:
        if self._ours():
            return
        if self._anchor is None:
            self._anchor = (x, y)
            return
        if abs(x - self._anchor[0]) + abs(y - self._anchor[1]) >= self.move_px:
            self._last_user_input = time.monotonic()
            self._anchor = (x, y)

    def on_click(self, *_) -> None:
        if not self._ours():
            self._last_user_input = time.monotonic()

    def on_key(self, key, *_) -> None:
        if self._ours():
            return
        self._last_user_input = time.monotonic()
        if getattr(key, "name", "") == "esc":
            now = time.monotonic()
            self._esc_times = [t for t in self._esc_times if now - t < 1.0] + [now]
            if len(self._esc_times) >= 2:
                self.stopped.set()

    @property
    def paused(self) -> bool:
        return time.monotonic() - self._last_user_input < self.resume_after_s

    def wait_while_paused(self, poll_s: float = 0.1) -> bool:
        """Block while the user is busy. Returns True if the agent had to wait (the screen may have changed)."""
        waited = False
        while self.paused and not self.stopped.is_set():
            waited = True
            time.sleep(poll_s)
        return waited

    def start(self) -> Override:
        from pynput import keyboard, mouse  # lazy

        self._listeners = [mouse.Listener(on_move=self.on_move, on_click=self.on_click),
                           keyboard.Listener(on_press=self.on_key)]
        for listener in self._listeners:
            listener.daemon = True
            listener.start()
        return self

    def stop(self) -> None:
        for listener in self._listeners:
            listener.stop()


class NoOverride(Override):
    """For dry runs and tests: never pauses, never stops."""

    def start(self) -> NoOverride:
        return self
