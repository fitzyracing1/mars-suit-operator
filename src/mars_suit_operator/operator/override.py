"""Latching human manual override. The wearer always wins.

The AI can read the override. It can never release it. A human has to clear
it, the same way a latching e-stop stays down until someone resets it.

If ``offswitch`` from https://github.com/fitzyracing1/offswitch is installed,
an OffSwitch can also kill AI actuation. That kill is fail-closed and only a
human can reset it. The built-in override works even without that package.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from ..frames import Command


class OverrideError(Exception):
    """The AI tried to do something only a human may do."""


@dataclass
class ManualOverride:
    """Latching wearer command. Once engaged, it stays engaged until released."""

    latched: bool = False
    command: Optional[Command] = None
    reason: str = ""
    engaged_at_s: Optional[float] = None

    def engage(self, command: Command, reason: str, time_s: float = 0.0) -> None:
        self.latched = True
        self.command = command
        self.reason = reason
        self.engaged_at_s = time_s
        if self.command.source != "human":
            self.command.source = "human"

    def release(self, confirmation: str) -> None:
        """Human-only reset. ``confirmation`` must be the phrase 'human reset'."""
        if confirmation.strip().lower() != "human reset":
            raise OverrideError("override release requires the phrase 'human reset'")
        self.latched = False
        self.command = None
        self.reason = ""
        self.engaged_at_s = None

    def try_ai_release(self) -> None:
        raise OverrideError("the AI cannot release a latched human override")


def load_offswitch(path: Optional[str] = None) -> Any:
    """Return an OffSwitch if the optional package is installed, else None."""
    try:
        from offswitch import OffSwitch  # type: ignore
    except ImportError:
        return None
    return OffSwitch(path) if path else OffSwitch()


def offswitch_killed(switch: Any) -> bool:
    if switch is None:
        return False
    try:
        switch.check()
    except Exception as exc:
        # KilledError is a BaseException in offswitch; treat any raise as killed
        # if the class name matches, otherwise fail closed.
        name = type(exc).__name__
        if name in {"KilledError", "OffSwitchError"} or "kill" in str(exc).lower():
            return True
        return True
    return False
