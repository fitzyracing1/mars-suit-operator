"""Tail a growing log file and run the operator on each new record."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Iterator, Optional

from ..operator.agent import Operator, TickResult
from .mapping import ColumnMap
from .readers import iter_records, record_to_frame


def watch_file(
    path: Path,
    mapping: ColumnMap,
    operator: Optional[Operator] = None,
    *,
    poll_s: float = 0.25,
    fmt: Optional[str] = None,
    sleep: Callable[[float], None] = time.sleep,
    should_stop: Optional[Callable[[], bool]] = None,
    max_idle_polls: Optional[int] = None,
) -> Iterator[TickResult]:
    """Yield a TickResult for each new CSV or JSONL record as the file grows.

    This is a polling tail, not an inotify watcher. ``max_idle_polls`` lets
    tests stop after the file stops growing. In production, leave it None
    and pass ``should_stop`` or interrupt the process.
    """
    path = Path(path)
    op = operator if operator is not None else Operator()
    kind = fmt or ("jsonl" if path.suffix.lower() in {".jsonl", ".ndjson"} else "csv")
    seen = 0
    header: Optional[str] = None
    idle = 0
    while True:
        if should_stop is not None and should_stop():
            return
        if not path.is_file():
            sleep(poll_s)
            idle += 1
            if max_idle_polls is not None and idle >= max_idle_polls:
                return
            continue
        text = path.read_text(encoding="utf-8")
        if kind == "csv":
            new_rows, header = _new_csv_rows(text, header, seen)
        else:
            lines = [ln for ln in text.splitlines() if ln.strip()]
            new_rows = lines[seen:]
            # JSONL records are re-parsed below through a temporary join
            text_chunk = "\n".join(new_rows)
            new_rows = text_chunk.splitlines() if text_chunk else []
        if not new_rows:
            sleep(poll_s)
            idle += 1
            if max_idle_polls is not None and idle >= max_idle_polls:
                return
            continue
        idle = 0
        from io import StringIO

        if kind == "csv":
            blob = (header or "") + "\n" + "\n".join(new_rows)
            records = list(iter_records(StringIO(blob), "csv"))
        else:
            records = list(iter_records(StringIO("\n".join(new_rows) + "\n"), "jsonl"))
        for record in records:
            frame = record_to_frame(record, mapping, index=seen)
            seen += 1
            if frame is not None:
                yield op.tick(frame)


def _new_csv_rows(text: str, header: Optional[str], seen: int) -> tuple:
    lines = text.splitlines()
    if not lines:
        return [], header
    hdr = lines[0]
    rows = lines[1:]
    return rows[seen:], hdr
