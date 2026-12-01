"""Injectable faults for the suit simulator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Fault:
    """A named off-nominal condition that starts at ``start_s``."""

    name: str
    start_s: float = 0.0
    end_s: Optional[float] = None
    # leak_rate is kPa/min of suit pressure loss if the regulator cannot keep up
    leak_kpa_per_min: float = 0.0
    scrubber_failed: bool = False
    fan_failed: bool = False
    coolant_failed: bool = False
    battery_drain_mult: float = 1.0
    comms_failed: bool = False
    dust_clog_frac: float = 0.0
    primary_o2_failed: bool = False
    wearer_hr_bpm: Optional[float] = None
    suppress_crew_input: bool = False

    def active(self, time_s: float) -> bool:
        if time_s < self.start_s:
            return False
        if self.end_s is not None and time_s >= self.end_s:
            return False
        return True


def leak(start_s: float = 30.0, rate_kpa_per_min: float = 3.0) -> Fault:
    return Fault(name="suit_leak", start_s=start_s, leak_kpa_per_min=rate_kpa_per_min)


def scrubber_failure(start_s: float = 30.0) -> Fault:
    return Fault(name="scrubber_failure", start_s=start_s, scrubber_failed=True)


def fan_failure(start_s: float = 30.0) -> Fault:
    return Fault(name="fan_failure", start_s=start_s, fan_failed=True)


def coolant_loss(start_s: float = 30.0) -> Fault:
    return Fault(name="coolant_loss", start_s=start_s, coolant_failed=True)


def battery_drain(start_s: float = 10.0, mult: float = 8.0) -> Fault:
    return Fault(name="battery_drain", start_s=start_s, battery_drain_mult=mult)


def comms_loss(start_s: float = 30.0) -> Fault:
    return Fault(name="comms_loss", start_s=start_s, comms_failed=True)


def dust_clog(start_s: float = 30.0, frac: float = 0.7) -> Fault:
    return Fault(name="dust_clog", start_s=start_s, dust_clog_frac=frac)


def primary_o2_failure(start_s: float = 30.0) -> Fault:
    return Fault(name="primary_o2_failure", start_s=start_s, primary_o2_failed=True)


def unresponsive(start_s: float = 20.0, hr_bpm: float = 0.0) -> Fault:
    return Fault(
        name="wearer_unresponsive",
        start_s=start_s,
        wearer_hr_bpm=hr_bpm,
        suppress_crew_input=True,
    )
