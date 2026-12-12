"""Run logging for the workflow scripts: readable timestamped lines, a structured event file, debug captures and GitHub annotations.

* ``info`` / ``warn`` / ``error`` print one line ``HH:MM:SS +seconds LEVEL [source] message`` (flushed, so a cancelled run still shows how far it got).
* ``event(kind, **data)`` appends one JSON object per line to the events file (every HTTP request, every file, every decision), which is
  where to look when the readable log is not enough: ``jq 'select(.source=="PUB-005")' public-events.jsonl``.
* ``save_debug`` keeps small evidence files (a page that had no matching link, a failing answer) under the debug directory.
* In GitHub Actions, ``warn`` / ``error`` also create annotations that show on the run page, and ``group`` folds long sections.
Standard library only.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path


class RunLog:
    def __init__(self, events=None, debug_dir=None):
        self.t0 = time.monotonic()
        self.tag = ""
        self.ci = os.environ.get("GITHUB_ACTIONS") == "true"
        self.events_path = Path(events) if events else None
        self.debug_dir = Path(debug_dir) if debug_dir else None
        self.debug_saved = {}
        if self.events_path:
            self.events_path.parent.mkdir(parents=True, exist_ok=True)
            self.events_path.write_text("", encoding="utf-8")

    def elapsed(self) -> float:
        return time.monotonic() - self.t0

    def _line(self, level: str, msg: str) -> None:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S")
        tag = f"[{self.tag}] " if self.tag else ""
        print(f"{stamp} +{self.elapsed():6.0f}s {level:5} {tag}{msg}", flush=True)

    def info(self, msg: str) -> None:
        self._line("INFO", msg)

    def warn(self, msg: str, title: str = "") -> None:
        self._line("WARN", msg)
        self.annotate("warning", title or self.tag or "warning", msg)

    def error(self, msg: str, title: str = "") -> None:
        self._line("ERROR", msg)
        self.annotate("error", title or self.tag or "error", msg)

    def annotate(self, level: str, title: str, msg: str) -> None:
        if self.ci:
            esc = lambda s: str(s).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::{level} title={esc(title)}::{esc(msg)[:900]}", flush=True)

    def event(self, kind: str, **data) -> None:
        if not self.events_path:
            return
        rec = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"), "t": round(self.elapsed(), 2),
               "source": self.tag or None, "kind": kind, **data}
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str, ensure_ascii=False) + "\n")

    @contextmanager
    def group(self, title: str):
        if self.ci:
            print(f"::group::{title}", flush=True)
        try:
            yield
        finally:
            if self.ci:
                print("::endgroup::", flush=True)

    def save_debug(self, name: str, data, limit: int = 200_000):
        """Keep ``data`` (str or bytes, cut at ``limit`` bytes) as <debug_dir>/<source>/<name>. Returns the path or None."""
        if not self.debug_dir:
            return None
        raw = data.encode("utf-8", "replace") if isinstance(data, str) else bytes(data)
        folder = self.debug_dir / (re.sub(r"[^A-Za-z0-9_.-]", "_", self.tag) or "run")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / re.sub(r"[^A-Za-z0-9_.-]", "_", name)
        path.write_bytes(raw[:limit])
        self.debug_saved.setdefault(self.tag, []).append(path.as_posix())
        self.event("debug_saved", path=path.as_posix(), bytes=min(len(raw), limit), truncated=len(raw) > limit)
        return path.as_posix()
