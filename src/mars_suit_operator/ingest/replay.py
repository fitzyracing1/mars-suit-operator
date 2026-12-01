"""Replay a recorded log through the operator."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator, List, Optional

from ..operator.agent import Operator, TickResult
from .mapping import ColumnMap, load_mapping
from .readers import load_frames


def replay(
    path: Path,
    mapping: ColumnMap,
    operator: Optional[Operator] = None,
) -> List[TickResult]:
    frames = load_frames(path, mapping)
    op = operator if operator is not None else Operator()
    return [op.tick(frame) for frame in frames]


def replay_iter(
    path: Path,
    mapping: ColumnMap,
    operator: Optional[Operator] = None,
) -> Iterator[TickResult]:
    op = operator if operator is not None else Operator()
    for frame in load_frames(path, mapping):
        yield op.tick(frame)


def load_mapping_or_path(mapping: Path | ColumnMap) -> ColumnMap:
    if isinstance(mapping, ColumnMap):
        return mapping
    return load_mapping(mapping)
