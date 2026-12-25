"""The few Win32 calls the agent needs, through ctypes. Every function is a safe no-op off Windows."""
from __future__ import annotations

import ctypes
import sys

IS_WINDOWS = sys.platform == "win32"


def make_dpi_aware() -> None:
    """Make screen capture, UI Automation rectangles and mouse moves all use physical pixels.

    Without this, on a 150 % display UIA reports one coordinate space and the mouse moves in another, and every click
    lands in the wrong place. Call it once, before anything touches the screen.
    """
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)          # per-monitor aware
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def foreground() -> int:
    return ctypes.windll.user32.GetForegroundWindow() if IS_WINDOWS else 0


def window_title(hwnd: int) -> str:
    if not IS_WINDOWS or not hwnd:
        return ""
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """The window's visible rectangle in physical pixels (left, top, right, bottom), or None.

    GetWindowRect includes the invisible resize border Windows 10/11 draws around a window, so ask DWM for the
    visible frame first.
    """
    if not IS_WINDOWS or not hwnd:
        return None
    rect = (ctypes.c_long * 4)()
    dwmwa_extended_frame_bounds = 9
    try:
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, dwmwa_extended_frame_bounds, ctypes.byref(rect), 16)
    except (AttributeError, OSError):
        hr = 1
    if hr != 0 and not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    left, top, right, bottom = rect
    return (left, top, right, bottom) if right > left and bottom > top else None


def focus(hwnd: int) -> bool:
    """Bring a window back to the front (after a confirm box or a question in the terminal)."""
    if not IS_WINDOWS or not hwnd:
        return False
    user32 = ctypes.windll.user32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                               # SW_RESTORE
    return bool(user32.SetForegroundWindow(hwnd))


def previous_window(skip: int) -> int:
    """The visible, titled top-level window just below `skip` (the terminal) in z-order: what the user was using."""
    if not IS_WINDOWS:
        return 0
    user32 = ctypes.windll.user32
    hwnd = user32.GetWindow(skip, 2) if skip else user32.GetTopWindow(0)   # GW_HWNDNEXT
    for _ in range(400):
        if not hwnd:
            break
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd) and window_title(hwnd).strip():
            ex_style = user32.GetWindowLongW(hwnd, -20)          # GWL_EXSTYLE
            if not ex_style & 0x80:                              # not WS_EX_TOOLWINDOW
                return hwnd
        hwnd = user32.GetWindow(hwnd, 2)
    return 0


def confirm_box(text: str, title: str = "DeskPilot: allow this action?") -> bool | None:
    """A topmost Yes/No box over every window. None when not on Windows (the caller falls back to the terminal)."""
    if not IS_WINDOWS:
        return None
    flags = 0x4 | 0x30 | 0x40000 | 0x10000 | 0x1000     # YESNO, ICONWARNING, TOPMOST, SETFOREGROUND, SYSTEMMODAL
    return ctypes.windll.user32.MessageBoxW(0, text, title, flags) == 6     # IDYES
