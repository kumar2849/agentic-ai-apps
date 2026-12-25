"""Finding what can be clicked: the OS accessibility tree, numbered.

Pixels alone make a model guess coordinates. The accessibility tree gives real buttons, fields and links with their
names and exact rectangles, so the model picks "click 12" and the executor clicks the centre of element 12.
"""
from __future__ import annotations

import sys
from typing import Protocol

from ..types import Element

# UI Automation control type ids -> short role names (the interactive ones only)
ROLES = {
    50000: "Button", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink", 50007: "ListItem",
    50011: "MenuItem", 50013: "RadioButton", 50015: "Slider", 50016: "Spinner", 50019: "TabItem", 50024: "TreeItem",
    50029: "DataItem", 50030: "Document", 50031: "SplitButton",
}
NAMED_ONLY = {"ListItem", "TreeItem", "DataItem", "Hyperlink"}       # unnamed ones are noise
PROP = {"rect": 30001, "ctype": 30003, "name": 30005, "focus": 30008, "enabled": 30010, "password": 30019,
        "offscreen": 30022, "value": 30045}
TREE_SCOPE_DESCENDANTS = 4


class Elements(Protocol):
    def read(self) -> tuple[str, list[Element]]: ...


class NoElements:
    """Pixel mode: no accessibility tree (non-Windows for now). The model gets the screenshot only."""

    def read(self) -> tuple[str, list[Element]]:
        return "unknown", []


class WindowsUIA:
    """Windows UI Automation, read in one cross-process call.

    Walking the tree node by node from Python costs one COM round trip per property per node: 700 ms and still
    incomplete on an Electron app. Instead, one FindAllBuildCache asks the app for every interactive, on-screen
    descendant with all the properties we need cached: ~150 ms for ~200 elements on a 4K VS Code window.
    """

    def __init__(self, max_elements: int = 150) -> None:
        import uiautomation as auto  # lazy: Windows only

        self.auto = auto
        self.max_elements = max_elements
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        self.cache = uia.CreateCacheRequest()
        for pid in PROP.values():
            self.cache.AddProperty(pid)
        types = list(ROLES)
        cond = uia.CreatePropertyCondition(PROP["ctype"], types[0])
        for t in types[1:]:
            cond = uia.CreateOrCondition(cond, uia.CreatePropertyCondition(PROP["ctype"], t))
        self.condition = uia.CreateAndCondition(cond, uia.CreatePropertyCondition(PROP["offscreen"], False))

    def read(self) -> tuple[str, list[Element]]:
        fg = self.auto.GetForegroundControl()
        win = fg.GetTopLevelControl() if fg else None
        if win is None:
            return "unknown", []
        title = win.Name or win.ClassName or "unknown"
        try:
            found = win.Element.FindAllBuildCache(TREE_SCOPE_DESCENDANTS, self.condition, self.cache)
        except Exception:                                       # the window closed while we looked
            return title, []
        raw = []
        for i in range(found.Length):
            try:
                el = self._element(found.GetElement(i))
            except Exception:
                continue
            if el is not None:
                raw.append(el)
        return title, number(raw, self.max_elements)

    @staticmethod
    def _element(e) -> Element | None:
        role = ROLES.get(e.CachedControlType)
        r = e.CachedBoundingRectangle
        name = (e.CachedName or "").strip()
        if role is None or r.right - r.left < 4 or r.bottom - r.top < 4 or (role in NAMED_ONLY and not name):
            return None
        password = bool(e.CachedIsPassword)
        value = ""
        if role in {"Edit", "ComboBox"} and not password:
            v = e.GetCachedPropertyValue(PROP["value"])
            value = v if isinstance(v, str) else ""
        return Element(0, role, name, r.left, r.top, r.right, r.bottom, enabled=bool(e.CachedIsEnabled),
                       focused=bool(e.CachedHasKeyboardFocus), password=password, value=value)


def number(elements: list[Element], limit: int) -> list[Element]:
    """Reading order (rows of ~12 px, then left to right), capped, keeping the focused element; ids from 1."""
    rows: list[list[Element]] = []
    for e in sorted(elements, key=lambda e: (e.top, e.left)):
        if rows and e.top - rows[-1][0].top <= 12:
            rows[-1].append(e)
        else:
            rows.append([e])
    ordered = [e for row in rows for e in sorted(row, key=lambda e: e.left)]
    kept = ordered[:limit]
    focused = next((e for e in ordered[limit:] if e.focused), None)
    if focused is not None:
        kept[-1] = focused
    return [Element(i + 1, e.role, e.name, e.left, e.top, e.right, e.bottom, e.enabled, e.focused, e.password,
                    e.value) for i, e in enumerate(kept)]


def default_elements() -> Elements:
    if sys.platform == "win32":
        try:
            return WindowsUIA()
        except ImportError:
            pass
    return NoElements()
