"""Deterministic rule-based safety core.

This core always wins over the optional language-model advisor. It does not
win over a latched human override (the wearer always wins). Thresholds that
are this toolkit's policy, rather than a cited NASA limit, are named as such
in ``constants``.
"""

from __future__ import annotations

from typing import Optional

from ..constants import (
    BATTERY_CAPACITY_WH,
    BATTERY_RETURN_MARGIN_S,
    DEFAULT_TIME_TO_HABITAT_S,
    HEAT_STORAGE_EMERGENCY_BTU,
    NOMINAL_FAN_ACFM,
    O2_RETURN_MARGIN_S,
    O2_USABLE_KG_PER_TANK,
    PPCO2_CAUTION_MMHG,
    PPCO2_MAX_MMHG,
    PRESSURE_CAUTION_KPA,
    SUIT_NOMINAL_EVA_KPA,
    SUIT_SOR_BACKUP_KPA,
    VENT_MAX_ACFM,
)
from ..frames import AlertLevel, Command, PowerMode, SensorFrame


def _o2_time_remaining_s(frame: SensorFrame) -> Optional[float]:
    remaining = frame.remaining_o2_kg()
    if remaining is None:
        return None
    # Same modeling assumption as the simulator: 1.8 lbm lasts 8 h at nominal
    # metabolic rate with no off-nominal leak.
    nominal_rate = O2_USABLE_KG_PER_TANK / (8.0 * 3600.0)
    if nominal_rate <= 0:
        return 0.0
    return remaining / nominal_rate


def _battery_time_remaining_s(frame: SensorFrame) -> Optional[float]:
    if frame.battery_wh is None:
        return None
    # 8-hour assumed budget at the starting capacity.
    if BATTERY_CAPACITY_WH <= 0:
        return 0.0
    frac = frame.battery_wh / BATTERY_CAPACITY_WH
    return frac * 8.0 * 3600.0


class SafetyCore:
    """Pure function from a sensor frame (plus return time) to a command."""

    def evaluate(
        self,
        frame: SensorFrame,
        time_to_habitat_s: float = DEFAULT_TIME_TO_HABITAT_S,
    ) -> Command:
        cmd = Command(
            o2_flow_frac=0.5,
            fan_acfm=frame.fan_acfm or NOMINAL_FAN_ACFM,
            coolant_flow_frac=frame.coolant_flow_frac or 0.6,
            power_mode=PowerMode.NOMINAL,
            source="safety",
            alert_level=AlertLevel.NOMINAL,
        )
        if frame.suit_pressure_kpa is not None:
            if frame.suit_pressure_kpa <= SUIT_SOR_BACKUP_KPA:
                cmd = cmd.with_alerts(
                    "suit pressure at or below the cited 3.6 psid SOR backup setpoint",
                    level=AlertLevel.WARNING,
                )
                cmd.o2_flow_frac = 1.0
                cmd.use_secondary_o2 = True
                cmd.recommend_return = True
                cmd.recommend_abort = True
            elif frame.suit_pressure_kpa < PRESSURE_CAUTION_KPA:
                cmd = cmd.with_alerts(
                    "suit pressure below this toolkit's caution band (4.1 psia)",
                    level=AlertLevel.CAUTION,
                )
                cmd.o2_flow_frac = 0.8
            elif frame.suit_pressure_kpa < SUIT_NOMINAL_EVA_KPA - 0.2:
                cmd.o2_flow_frac = 0.7

        if frame.ppco2_mmhg is not None:
            if frame.ppco2_mmhg >= PPCO2_MAX_MMHG:
                cmd = cmd.with_alerts(
                    "ppCO2 at or above NASA's cited maximum of 3 mmHg",
                    level=AlertLevel.WARNING,
                )
                cmd.fan_acfm = VENT_MAX_ACFM
                cmd.recommend_return = True
                cmd.recommend_abort = True
            elif frame.ppco2_mmhg >= PPCO2_CAUTION_MMHG:
                cmd = cmd.with_alerts(
                    "ppCO2 above this toolkit's 2 mmHg caution (not a NASA limit)",
                    level=AlertLevel.CAUTION,
                )
                cmd.fan_acfm = max(cmd.fan_acfm or NOMINAL_FAN_ACFM, 7.0)
            if frame.scrubber_ok is False:
                cmd = cmd.with_alerts(
                    "CO2 scrubber reported failed",
                    level=max_level(cmd.alert_level, AlertLevel.WARNING),
                )
                cmd.fan_acfm = VENT_MAX_ACFM

        o2_time = _o2_time_remaining_s(frame)
        if o2_time is not None and o2_time < time_to_habitat_s + O2_RETURN_MARGIN_S:
            cmd = cmd.with_alerts(
                "oxygen remaining is below time-to-habitat plus the toolkit margin",
                level=max_level(cmd.alert_level, AlertLevel.WARNING),
            )
            cmd.use_secondary_o2 = True
            cmd.recommend_return = True

        batt_time = _battery_time_remaining_s(frame)
        if batt_time is not None and batt_time < time_to_habitat_s + BATTERY_RETURN_MARGIN_S:
            cmd = cmd.with_alerts(
                "battery remaining is below time-to-habitat plus the toolkit margin",
                level=max_level(cmd.alert_level, AlertLevel.WARNING),
            )
            cmd.power_mode = PowerMode.SHED
            cmd.recommend_return = True

        if (
            frame.heat_storage_btu is not None
            and frame.heat_storage_btu >= HEAT_STORAGE_EMERGENCY_BTU
        ):
            cmd = cmd.with_alerts(
                "heat storage approaching the cited 300 BTU allowable crew load",
                level=max_level(cmd.alert_level, AlertLevel.WARNING),
            )
            cmd.coolant_flow_frac = 1.0
            cmd.recommend_return = True

        if frame.coolant_ok is False:
            cmd = cmd.with_alerts(
                "coolant loop reported failed",
                level=max_level(cmd.alert_level, AlertLevel.WARNING),
            )
            cmd.coolant_flow_frac = 1.0
            cmd.fan_acfm = max(cmd.fan_acfm or NOMINAL_FAN_ACFM, 7.0)
            cmd.recommend_return = True

        if frame.comms_ok is False:
            cmd = cmd.with_alerts(
                "communications lost; holding last safe life-support commands",
                level=max_level(cmd.alert_level, AlertLevel.CAUTION),
            )

        if frame.leak_rate_kpa_per_min is not None and frame.leak_rate_kpa_per_min > 0.2:
            cmd = cmd.with_alerts(
                "suit leak indicated",
                level=max_level(cmd.alert_level, AlertLevel.WARNING),
            )
            cmd.o2_flow_frac = 1.0
            cmd.recommend_return = True

        return cmd


def max_level(a: AlertLevel, b: AlertLevel) -> AlertLevel:
    order = [
        AlertLevel.NOMINAL,
        AlertLevel.CAUTION,
        AlertLevel.WARNING,
        AlertLevel.EMERGENCY,
    ]
    return order[max(order.index(a), order.index(b))]
