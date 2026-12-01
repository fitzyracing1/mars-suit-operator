"""Append-only event log for operator decisions, emergencies, and overrides."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, List, TextIO


@dataclass
class Event:
    time_s: float
    kind: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)


class EventLog:
    def __init__(self) -> None:
        self.events: List[Event] = []

    def record(self, time_s: float, kind: str, message: str, **data: Any) -> Event:
        event = Event(time_s=time_s, kind=kind, message=message, data=data)
        self.events.append(event)
        return event

    def of_kind(self, kind: str) -> List[Event]:
        return [e for e in self.events if e.kind == kind]

    def write_jsonl(self, dest: TextIO) -> None:
        for event in self.events:
            dest.write(event.to_json() + "\n")

    def emergency_messages(self) -> List[str]:
        return [e.message for e in self.events if e.kind.startswith("emergency")]
