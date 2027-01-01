"""The same run as one web page with nothing to install: click any piece of the answer to see what else was possible."""
from __future__ import annotations

import json
from dataclasses import asdict
from importlib.resources import files

from .show import Run


def as_page(run: Run) -> str:
    # "<" is escaped so that text from a person or a model can never close the script block.
    data = json.dumps(asdict(run), ensure_ascii=False).replace("<", "\\u003c")
    return files("press_enter").joinpath("page.html").read_text(encoding="utf-8").replace("/*RUN*/null", data)
