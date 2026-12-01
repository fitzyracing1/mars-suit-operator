"""CSV and JSONL readers that honor a column map and never invent values."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, List, Optional, TextIO

from ..frames import SensorFrame, SourceKind
from .mapping import ColumnMap

_FRAME_FIELDS = {
    "suit_pressure_kpa",
    "ppo2_kpa",
    "ppco2_mmhg",
    "o2_primary_kg",
    "o2_secondary_kg",
    "fan_acfm",
    "coolant_inlet_c",
    "coolant_flow_frac",
    "battery_wh",
    "leak_rate_kpa_per_min",
    "dust_load_frac",
    "metabolic_w",
    "heat_storage_btu",
    "body_core_c",
    "heart_rate_bpm",
    "last_crew_input_s",
    "position_x_m",
    "position_y_m",
    "env_pressure_kpa",
    "env_temp_c",
    "cabin_pressure_torr",
    "cabin_ppco2_torr",
    "cabin_ppo2_torr",
    "cabin_temp_c",
}
_BOOL_FIELDS = {"comms_ok", "coolant_ok", "scrubber_ok"}
_STR_FIELDS = {"env_dust_opacity"}


def load_frames(path: Path, mapping: ColumnMap) -> List[SensorFrame]:
    path = Path(path)
    with path.open(encoding="utf-8", newline="") as handle:
        if path.suffix.lower() in {".jsonl", ".ndjson"}:
            return list(_iter_jsonl(handle, mapping))
        return list(_iter_csv(handle, mapping))


def iter_records(handle: TextIO, fmt: str) -> Iterable[dict]:
    if fmt in {"jsonl", "ndjson"}:
        for line in handle:
            if line.strip():
                obj = json.loads(line)
                if isinstance(obj, dict):
                    yield obj
    else:
        yield from csv.DictReader(handle)


def _iter_csv(handle: TextIO, mapping: ColumnMap) -> Iterable[SensorFrame]:
    for index, row in enumerate(csv.DictReader(handle)):
        frame = record_to_frame(row, mapping, index=index)
        if frame is not None:
            yield frame


def _iter_jsonl(handle: TextIO, mapping: ColumnMap) -> Iterable[SensorFrame]:
    for index, line in enumerate(handle):
        if not line.strip():
            continue
        obj = json.loads(line)
        if not isinstance(obj, dict):
            continue
        frame = record_to_frame(obj, mapping, index=index)
        if frame is not None:
            yield frame


def record_to_frame(row: dict, mapping: ColumnMap, index: int = 0) -> Optional[SensorFrame]:
    kind = _kind(mapping.source_kind)
    time_s = _time(row, mapping, index)
    kwargs = {
        "time_s": time_s,
        "source_kind": kind,
        "source_name": mapping.source_name,
        "raw": {k: v for k, v in row.items() if v is not None and str(v) != ""},
        "notes": (
            f"log source is {kind.value}, not invented suit telemetry"
            if kind is not SourceKind.SUIT_SIM
            else "user-supplied suit log; values are not simulated here",
        ),
    }
    for column, spec in mapping.columns.items():
        if column not in row and spec.field not in row:
            # allow mapping either by file column name or already-normalized name
            raw = row.get(column)
        else:
            raw = row.get(column, row.get(spec.field))
        if spec.field in _STR_FIELDS:
            text = "" if raw is None else str(raw).strip()
            if text and text not in spec.missing:
                kwargs[spec.field] = text
            continue
        if spec.field in _BOOL_FIELDS:
            parsed = _as_bool(raw)
            if parsed is not None:
                kwargs[spec.field] = parsed
            continue
        if spec.field not in _FRAME_FIELDS:
            continue
        value = mapping.convert(column, raw)
        if value is not None:
            kwargs[spec.field] = value
    return SensorFrame(**kwargs)


def _kind(name: str) -> SourceKind:
    try:
        return SourceKind(name)
    except ValueError:
        return SourceKind.UNKNOWN


def _time(row: dict, mapping: ColumnMap, index: int) -> float:
    if not mapping.time_column or mapping.time_column not in row:
        return float(index)
    raw = row[mapping.time_column]
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError):
        return float(index)
    unit = mapping.time_unit.lower()
    if unit in {"ms", "millisecond", "milliseconds"}:
        return value / 1000.0
    if unit in {"min", "minute", "minutes"}:
        return value * 60.0
    if unit in {"hr", "hour", "hours"}:
        return value * 3600.0
    return value


def _as_bool(raw: object) -> Optional[bool]:
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if text in {"1", "true", "yes", "on", "ok"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return None
