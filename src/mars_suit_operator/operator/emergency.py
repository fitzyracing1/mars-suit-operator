"""Deterministic emergency mode for the simulated suit operator.

This is a desktop safety logic demo. It is not a flight emergency system
and must never be used to operate real life-support equipment.

Triggers are deterministic. Actions run in a fixed priority order:

1. Purge / switch to secondary oxygen
2. Isolate the leak
3. Shed power to life support only
4. Return-to-habitat guidance with a consumables countdown
5. Distress beacon with last-known position

A latched human override still wins: the wearer can hold or change actuators.
Emergencies stay in the log either way.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from ..constants import (
    BATTERY_CAPACITY_WH,
    BATTERY_RETURN_MARGIN_S,
    CREW_INPUT_TIMEOUT_S,
    DEFAULT_TIME_TO_HABITAT_S,
    HEART_RATE_UNRESPONSIVE_BPM,
    HEAT_STORAGE_EMERGENCY_BTU,
    LEAK_EMERGENCY_KPA_PER_MIN,
    NOMINAL_FAN_ACFM,
    O2_RETURN_MARGIN_S,
    O2_USABLE_KG_PER_TANK,
    PPCO2_MAX_MMHG,
    RAPID_PRESSURE_DROP_KPA_PER_S,
    SUIT_SOR_BACKUP_KPA,
    VENT_MAX_ACFM,
)
from ..frames import AlertLevel, Command, PowerMode, SensorFrame
from .eventlog import EventLog
from .safety import _battery_time_remaining_s, _o2_time_remaining_s

# Priority order, lowest number first.
ACTION_PURGE_OR_SECONDARY = "purge_or_secondary_o2"
ACTION_ISOLATE_LEAK = "isolate_leak"
ACTION_SHED_POWER = "shed_power_life_support_only"
ACTION_RETURN_GUIDANCE = "return_to_habitat_guidance"
ACTION_DISTRESS_BEACON = "distress_beacon"
PRIORITY_ORDER = (
    ACTION_PURGE_OR_SECONDARY,
    ACTION_ISOLATE_LEAK,
    ACTION_SHED_POWER,
    ACTION_RETURN_GUIDANCE,
    ACTION_DISTRESS_BEACON,
)

TRIGGER_LEAK = "rapid_pressure_drop_or_leak"
TRIGGER_CO2 = "co2_rise_or_scrubber_failure"
TRIGGER_LOW_O2 = "low_oxygen"
TRIGGER_HEAT = "overheating_or_coolant_loss"
TRIGGER_BATTERY = "low_battery_vs_return_budget"
TRIGGER_UNRESPONSIVE = "wearer_unresponsive"


@dataclass
class EmergencyState:
    """Latched emergency until a human clears it or the caller resets the sim."""

    active: bool = False
    triggers: List[str] = field(default_factory=list)
    actions: List[str] = field(default_factory=list)
    first_at_s: Optional[float] = None


class EmergencyCore:
    """Detect emergencies and build the priority-ordered action command."""

    def __init__(self, log: Optional[EventLog] = None) -> None:
        self.state = EmergencyState()
        self.log = log if log is not None else EventLog()
        self._last_pressure_kpa: Optional[float] = None
        self._last_time_s: Optional[float] = None

    def reset(self) -> None:
        self.state = EmergencyState()
        self._last_pressure_kpa = None
        self._last_time_s = None

    def human_clear(self, confirmation: str) -> None:
        if confirmation.strip().lower() != "human reset":
            raise ValueError("emergency clear requires the phrase 'human reset'")
        self.state = EmergencyState()

    def evaluate(
        self,
        frame: SensorFrame,
        time_to_habitat_s: float = DEFAULT_TIME_TO_HABITAT_S,
    ) -> Tuple[EmergencyState, Optional[Command]]:
        triggers = list(self._detect(frame, time_to_habitat_s))
        # Latch: once an emergency has fired, keep it active so the countdown
        # and beacon stay in the log even if a reading flickers.
        if triggers:
            new = [t for t in triggers if t not in self.state.triggers]
            if not self.state.active:
                self.state.active = True
                self.state.first_at_s = frame.time_s
                self.log.record(
                    frame.time_s,
                    "emergency_declared",
                    "emergency mode declared",
                    triggers=list(triggers),
                )
            for trig in new:
                self.state.triggers.append(trig)
                self.log.record(
                    frame.time_s,
                    "emergency_trigger",
                    f"emergency trigger: {trig}",
                    trigger=trig,
                )
        self._remember_pressure(frame)

        if not self.state.active:
            return self.state, None

        actions, command = self._plan(frame, time_to_habitat_s)
        newly = [a for a in actions if a not in self.state.actions]
        self.state.actions = list(actions)
        for action in newly:
            self.log.record(
                frame.time_s,
                "emergency_action",
                f"emergency action: {action}",
                action=action,
            )
        if command.beacon_message:
            self.log.record(
                frame.time_s,
                "emergency_beacon",
                command.beacon_message,
                position_x_m=frame.position_x_m,
                position_y_m=frame.position_y_m,
            )
        if command.return_guidance:
            self.log.record(
                frame.time_s,
                "emergency_guidance",
                command.return_guidance,
                countdown_s=command.consumables_countdown_s,
            )
        return self.state, command

    def _detect(self, frame: SensorFrame, time_to_habitat_s: float) -> Sequence[str]:
        found: List[str] = []
        drop = self._pressure_drop_kpa_per_s(frame)
        leak = frame.leak_rate_kpa_per_min or 0.0
        if (
            (drop is not None and drop >= RAPID_PRESSURE_DROP_KPA_PER_S)
            or leak >= LEAK_EMERGENCY_KPA_PER_MIN
            or (
                frame.suit_pressure_kpa is not None
                and frame.suit_pressure_kpa <= SUIT_SOR_BACKUP_KPA
            )
        ):
            found.append(TRIGGER_LEAK)

        if frame.ppco2_mmhg is not None and (
            frame.ppco2_mmhg >= PPCO2_MAX_MMHG or frame.scrubber_ok is False
        ):
            # Scrubber failure is an emergency even before ppCO2 has reached
            # the cited 3 mmHg maximum, because the reading will climb.
            found.append(TRIGGER_CO2)

        o2_time = _o2_time_remaining_s(frame)
        if o2_time is not None and o2_time < time_to_habitat_s + O2_RETURN_MARGIN_S:
            found.append(TRIGGER_LOW_O2)
        if frame.o2_primary_kg is not None and frame.o2_primary_kg <= 0.02:
            if TRIGGER_LOW_O2 not in found:
                found.append(TRIGGER_LOW_O2)

        if (frame.coolant_ok is False) or (
            frame.heat_storage_btu is not None
            and frame.heat_storage_btu >= HEAT_STORAGE_EMERGENCY_BTU
        ):
            found.append(TRIGGER_HEAT)

        batt_time = _battery_time_remaining_s(frame)
        if batt_time is not None and batt_time < time_to_habitat_s + BATTERY_RETURN_MARGIN_S:
            found.append(TRIGGER_BATTERY)

        if self._unresponsive(frame):
            found.append(TRIGGER_UNRESPONSIVE)
        return found

    def _unresponsive(self, frame: SensorFrame) -> bool:
        # Only fire when the frame actually carries a heart-rate proxy and/or
        # a last-input timestamp. Log replay without those columns must not
        # invent an unresponsive wearer.
        has_hr = frame.heart_rate_bpm is not None
        has_input = frame.last_crew_input_s is not None
        if not has_hr and not has_input:
            return False
        hr_bad = (
            has_hr
            and frame.heart_rate_bpm is not None
            and (frame.heart_rate_bpm <= HEART_RATE_UNRESPONSIVE_BPM)
        )
        input_bad = False
        if has_input and frame.last_crew_input_s is not None:
            input_bad = (frame.time_s - frame.last_crew_input_s) >= CREW_INPUT_TIMEOUT_S
        if has_hr and has_input:
            return hr_bad or (input_bad and hr_bad)
        if has_hr:
            return hr_bad
        return input_bad

    def _pressure_drop_kpa_per_s(self, frame: SensorFrame) -> Optional[float]:
        if frame.suit_pressure_kpa is None or self._last_pressure_kpa is None:
            return None
        if self._last_time_s is None:
            return None
        dt = frame.time_s - self._last_time_s
        if dt <= 0:
            return None
        return (self._last_pressure_kpa - frame.suit_pressure_kpa) / dt

    def _remember_pressure(self, frame: SensorFrame) -> None:
        if frame.suit_pressure_kpa is not None:
            self._last_pressure_kpa = frame.suit_pressure_kpa
            self._last_time_s = frame.time_s

    def _plan(self, frame: SensorFrame, time_to_habitat_s: float) -> Tuple[List[str], Command]:
        triggers = list(self.state.triggers)
        actions: List[str] = []
        cmd = Command(
            source="emergency",
            alert_level=AlertLevel.EMERGENCY,
            recommend_return=True,
            recommend_abort=True,
            fan_acfm=max(frame.fan_acfm or NOMINAL_FAN_ACFM, NOMINAL_FAN_ACFM),
            coolant_flow_frac=1.0,
            o2_flow_frac=1.0,
        )

        needs_o2 = any(t in triggers for t in (TRIGGER_LEAK, TRIGGER_LOW_O2, TRIGGER_CO2))
        if needs_o2:
            actions.append(ACTION_PURGE_OR_SECONDARY)
            cmd.use_secondary_o2 = True
            if TRIGGER_LEAK in triggers or TRIGGER_CO2 in triggers:
                # Open-loop purge both helps hold pressure makeup path and
                # washes CO2 if the scrubber has failed (AEMU secondary loop).
                cmd.purge_open = True
                cmd.fan_acfm = VENT_MAX_ACFM

        if TRIGGER_LEAK in triggers:
            actions.append(ACTION_ISOLATE_LEAK)
            cmd.isolate_leak = True

        # Power shedding to life support only — every declared emergency.
        actions.append(ACTION_SHED_POWER)
        cmd.power_mode = PowerMode.LIFE_SUPPORT_ONLY

        countdown = self._countdown_s(frame, time_to_habitat_s)
        guidance = self._guidance(frame, time_to_habitat_s, countdown)
        actions.append(ACTION_RETURN_GUIDANCE)
        cmd.consumables_countdown_s = countdown
        cmd.return_guidance = guidance
        cmd.recommend_return = True

        actions.append(ACTION_DISTRESS_BEACON)
        cmd.send_distress = True
        cmd.beacon_message = self._beacon(frame, triggers, countdown)

        cmd.alerts = tuple(
            [f"EMERGENCY: {t}" for t in triggers] + [f"action: {a}" for a in actions]
        )
        # Keep priority order even if some were skipped.
        ordered = [a for a in PRIORITY_ORDER if a in actions]
        return ordered, cmd

    def _countdown_s(self, frame: SensorFrame, time_to_habitat_s: float) -> float:
        candidates = [time_to_habitat_s]
        o2_time = _o2_time_remaining_s(frame)
        batt_time = _battery_time_remaining_s(frame)
        if o2_time is not None:
            candidates.append(o2_time)
        if batt_time is not None:
            candidates.append(batt_time)
        return max(0.0, min(candidates))

    def _guidance(self, frame: SensorFrame, time_to_habitat_s: float, countdown_s: float) -> str:
        pos = "unknown position"
        if frame.position_x_m is not None and frame.position_y_m is not None:
            pos = f"x={frame.position_x_m:.0f} m, y={frame.position_y_m:.0f} m"
        minutes = countdown_s / 60.0
        walk = time_to_habitat_s / 60.0
        return (
            f"Return to habitat now. Last known position {pos}. "
            f"Consumables countdown {minutes:.1f} min "
            f"(planned walk-back {walk:.1f} min). "
            "This is a simulation message, not a flight procedure."
        )

    def _beacon(self, frame: SensorFrame, triggers: Sequence[str], countdown_s: float) -> str:
        pos = "position unknown"
        if frame.position_x_m is not None and frame.position_y_m is not None:
            pos = f"last known position x={frame.position_x_m:.0f} m y={frame.position_y_m:.0f} m"
        trigger_text = ", ".join(triggers) if triggers else "unspecified"
        return (
            f"DISTRESS (simulation only). Mars EVA suit operator emergency. "
            f"Triggers: {trigger_text}. {pos}. "
            f"Consumables countdown {countdown_s / 60.0:.1f} min. "
            f"t={frame.time_s:.0f}s source={frame.source_kind.value}."
        )


# Re-export for tests that need the battery helper without a circular import
# from safety in a different form.
def battery_time_remaining_s(frame: SensorFrame) -> Optional[float]:
    if frame.battery_wh is None:
        return None
    if BATTERY_CAPACITY_WH <= 0:
        return 0.0
    return (frame.battery_wh / BATTERY_CAPACITY_WH) * 8.0 * 3600.0


def o2_time_remaining_s(frame: SensorFrame) -> Optional[float]:
    remaining = frame.remaining_o2_kg()
    if remaining is None:
        return None
    rate = O2_USABLE_KG_PER_TANK / (8.0 * 3600.0)
    return remaining / rate
