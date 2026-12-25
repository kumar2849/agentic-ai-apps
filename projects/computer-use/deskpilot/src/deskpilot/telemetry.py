"""Every stage is timed. A run writes one JSON line per event to runs/<stamp>.jsonl and prints a summary."""
from __future__ import annotations

import json
import statistics
import time
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path


class Trace:
    def __init__(self, folder: Path | None = None) -> None:
        self.t0 = time.perf_counter()
        self.spans: dict[str, list[float]] = defaultdict(list)
        self.events: list[dict] = []
        self.path = None
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
            self.path = folder / time.strftime("%Y%m%d-%H%M%S.jsonl")

    def now_ms(self) -> float:
        return (time.perf_counter() - self.t0) * 1000

    @contextmanager
    def span(self, name: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            self.record(name, (time.perf_counter() - start) * 1000)

    def record(self, name: str, ms: float) -> None:
        self.spans[name].append(ms)

    def event(self, kind: str, **data) -> None:
        row = {"t_ms": round(self.now_ms(), 1), "kind": kind, **data}
        self.events.append(row)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def summary(self) -> str:
        if not self.spans:
            return "no timings"
        rows = ["stage                     n    p50 ms    p95 ms"]
        for name, values in sorted(self.spans.items()):
            vals = sorted(values)
            p95 = vals[min(len(vals) - 1, round(0.95 * (len(vals) - 1)))]
            rows.append(f"{name:24s} {len(vals):3d} {statistics.median(vals):9.1f} {p95:9.1f}")
        return "\n".join(rows)
