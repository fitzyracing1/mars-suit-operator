"""Column mapping for CSV and JSONL logs.

Each mapping names the source kind (suit, ISS cabin, rover environment, or
user log) so rover or cabin columns are never treated as suit telemetry.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class FieldMap:
    field: str
    unit: str = ""
    scale: float = 1.0
    offset: float = 0.0
    missing: tuple = ("", "--", "null", "None", "-999", "-9.990E+02", "-9.99e+02")


@dataclass
class ColumnMap:
    source_kind: str
    source_name: str
    time_column: Optional[str] = None
    time_unit: str = "s"
    columns: Dict[str, FieldMap] = field(default_factory=dict)
    fill_below: Optional[float] = -900.0

    def convert(self, column: str, raw: Any) -> Optional[float]:
        spec = self.columns.get(column)
        if spec is None:
            return None
        if raw is None:
            return None
        text = str(raw).strip()
        if text in spec.missing or text.upper() in {m.upper() for m in spec.missing}:
            return None
        try:
            value = float(text)
        except (TypeError, ValueError):
            return None
        if self.fill_below is not None and value <= self.fill_below:
            return None
        return value * spec.scale + spec.offset


def load_mapping(path: Path) -> ColumnMap:
    text = Path(path).read_text(encoding="utf-8")
    data = _parse(text, Path(path))
    columns = {}
    for key, spec in (data.get("columns") or {}).items():
        if isinstance(spec, str):
            columns[key] = FieldMap(field=spec)
        else:
            columns[key] = FieldMap(
                field=str(spec["field"]),
                unit=str(spec.get("unit") or ""),
                scale=float(spec.get("scale", 1.0)),
                offset=float(spec.get("offset", 0.0)),
                missing=tuple(spec.get("missing") or FieldMap.missing),
            )
    return ColumnMap(
        source_kind=str(data["source_kind"]),
        source_name=str(data.get("source_name") or Path(path).stem),
        time_column=data.get("time_column"),
        time_unit=str(data.get("time_unit") or "s"),
        columns=columns,
        fill_below=data.get("fill_below", -900.0),
    )


def _parse(text: str, path: Path) -> dict:
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("mapping JSON must be an object")
        return data
    return _parse_simple_yaml(text)


def _parse_simple_yaml(text: str) -> dict:
    """A tiny YAML subset so the toolkit has no third-party runtime dependency."""
    data: dict = {"columns": {}}
    current_col: Optional[str] = None
    for raw in text.splitlines():
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0 and line.endswith(":") and not line.startswith("-"):
            key = line[:-1].strip()
            if key == "columns":
                current_col = None
                continue
            current_col = None
            continue
        if indent == 0 and ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = _scalar(value)
            current_col = None
            continue
        if indent > 0 and ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if indent <= 2 and value == "":
                current_col = key
                data["columns"][current_col] = {}
            elif current_col and indent >= 4:
                data["columns"][current_col][key] = _scalar(value)
            elif indent <= 2 and value:
                # shorthand: column: field_name
                data["columns"][key] = {"field": _scalar(value)}
                current_col = key
    return data


def _scalar(value: str) -> Any:
    text = value.strip()
    if text.lower() in {"null", "none", "~"}:
        return None
    if text.lower() == "true":
        return True
    if text.lower() == "false":
        return False
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    try:
        if "." in text or "e" in text.lower():
            return float(text)
        return int(text)
    except ValueError:
        return text
