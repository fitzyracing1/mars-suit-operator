"""Sensor frames and actuator commands.

A frame may be partial. Missing fields stay None — they are never invented.
``source_kind`` says what the data actually is (a simulated suit, ISS cabin
telemetry, rover weather, or a user log). Rover pressure is environment
pressure, not suit pressure. ISS cabin readings are habitat readings, not
suit readings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class SourceKind(str, Enum):
    SUIT_SIM = "suit_sim"
    ISS_CABIN = "iss_cabin"
    ROVER_ENVIRONMENT = "rover_environment"
    USER_LOG = "user_log"
    UNKNOWN = "unknown"


class AlertLevel(str, Enum):
    NOMINAL = "nominal"
    CAUTION = "caution"
    WARNING = "warning"
    EMERGENCY = "emergency"


class PowerMode(str, Enum):
    NOMINAL = "nominal"
    SHED = "shed"
    LIFE_SUPPORT_ONLY = "life_support_only"


@dataclass
class SensorFrame:
    """One sample of sensors, from the simulator or from a log."""

    time_s: float
    source_kind: SourceKind
    source_name: str
    # Suit sensors (optional)
    suit_pressure_kpa: Optional[float] = None
    ppo2_kpa: Optional[float] = None
    ppco2_mmhg: Optional[float] = None
    o2_primary_kg: Optional[float] = None
    o2_secondary_kg: Optional[float] = None
    fan_acfm: Optional[float] = None
    coolant_inlet_c: Optional[float] = None
    coolant_flow_frac: Optional[float] = None
    coolant_ok: Optional[bool] = None
    battery_wh: Optional[float] = None
    comms_ok: Optional[bool] = None
    leak_rate_kpa_per_min: Optional[float] = None
    dust_load_frac: Optional[float] = None
    scrubber_ok: Optional[bool] = None
    metabolic_w: Optional[float] = None
    heat_storage_btu: Optional[float] = None
    body_core_c: Optional[float] = None
    heart_rate_bpm: Optional[float] = None
    last_crew_input_s: Optional[float] = None
    position_x_m: Optional[float] = None
    position_y_m: Optional[float] = None
    # Environment (optional). Never treat these as suit sensors.
    env_pressure_kpa: Optional[float] = None
    env_temp_c: Optional[float] = None
    env_dust_opacity: Optional[str] = None
    # ISS / habitat cabin (optional). Never treat these as suit sensors.
    cabin_pressure_torr: Optional[float] = None
    cabin_ppco2_torr: Optional[float] = None
    cabin_ppo2_torr: Optional[float] = None
    cabin_temp_c: Optional[float] = None
    notes: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict)

    def remaining_o2_kg(self) -> Optional[float]:
        if self.o2_primary_kg is None and self.o2_secondary_kg is None:
            return None
        return (self.o2_primary_kg or 0.0) + (self.o2_secondary_kg or 0.0)


@dataclass
class Command:
    """Actuator request produced by the operator, a human, or a test."""

    o2_flow_frac: Optional[float] = None
    fan_acfm: Optional[float] = None
    coolant_flow_frac: Optional[float] = None
    power_mode: Optional[PowerMode] = None
    use_secondary_o2: Optional[bool] = None
    purge_open: Optional[bool] = None
    isolate_leak: Optional[bool] = None
    recommend_return: bool = False
    recommend_abort: bool = False
    send_distress: bool = False
    alert_level: AlertLevel = AlertLevel.NOMINAL
    alerts: tuple[str, ...] = ()
    source: str = "none"
    consumables_countdown_s: Optional[float] = None
    return_guidance: Optional[str] = None
    beacon_message: Optional[str] = None

    def with_alerts(self, *messages: str, level: Optional[AlertLevel] = None) -> Command:
        merged = list(self.alerts)
        for msg in messages:
            if msg not in merged:
                merged.append(msg)
        new_level = level if level is not None else self.alert_level
        return Command(
            o2_flow_frac=self.o2_flow_frac,
            fan_acfm=self.fan_acfm,
            coolant_flow_frac=self.coolant_flow_frac,
            power_mode=self.power_mode,
            use_secondary_o2=self.use_secondary_o2,
            purge_open=self.purge_open,
            isolate_leak=self.isolate_leak,
            recommend_return=self.recommend_return,
            recommend_abort=self.recommend_abort,
            send_distress=self.send_distress,
            alert_level=new_level,
            alerts=tuple(merged),
            source=self.source,
            consumables_countdown_s=self.consumables_countdown_s,
            return_guidance=self.return_guidance,
            beacon_message=self.beacon_message,
        )
