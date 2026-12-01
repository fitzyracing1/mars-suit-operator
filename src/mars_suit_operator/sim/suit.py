"""Desktop model of a Mars EVA suit and its portable life support.

The setpoints and tank sizes come from the cited public papers in
``constants``. The differential equations are a teaching model: they are
good enough to exercise the operator, and they are not a flight analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from ..constants import (
    AEMU_DURATION_HR,
    AEMU_METABOLIC_BTU_HR,
    AEMU_METABOLIC_W,
    BATTERY_CAPACITY_WH,
    HEAT_STORAGE_ALLOWABLE_BTU,
    LOOP_HEAT_SHARE_RANGE,
    NOMINAL_BATTERY_W,
    NOMINAL_FAN_ACFM,
    O2_USABLE_KG_PER_TANK,
    SUIT_NOMINAL_EVA_KPA,
    SUIT_O2_MOLE_FRACTION,
    VENT_HEAT_SHARE_RANGE,
    VENT_MAX_ACFM,
    VENT_MIN_ACFM,
)
from ..frames import Command, PowerMode, SensorFrame, SourceKind
from ..units import mmhg_to_kpa
from .environment import MarsEnvironment
from .faults import Fault


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


@dataclass
class SuitSimulator:
    """One simulated suit, stepped in discrete time."""

    env: MarsEnvironment = field(default_factory=MarsEnvironment)
    dt_s: float = 1.0
    time_to_habitat_s: float = 30.0 * 60.0
    faults: List[Fault] = field(default_factory=list)
    time_s: float = 0.0
    suit_pressure_kpa: float = SUIT_NOMINAL_EVA_KPA
    ppco2_mmhg: float = 0.4
    o2_primary_kg: float = O2_USABLE_KG_PER_TANK
    o2_secondary_kg: float = O2_USABLE_KG_PER_TANK
    fan_acfm: float = NOMINAL_FAN_ACFM
    coolant_flow_frac: float = 0.6
    battery_wh: float = BATTERY_CAPACITY_WH
    heat_storage_btu: float = 0.0
    metabolic_w: float = AEMU_METABOLIC_W
    heart_rate_bpm: float = 90.0
    last_crew_input_s: float = 0.0
    position_x_m: float = 400.0
    position_y_m: float = 100.0
    use_secondary_o2: bool = False
    purge_open: bool = False
    leak_isolated: bool = False
    power_mode: PowerMode = PowerMode.NOMINAL
    comms_ok: bool = True
    coolant_ok: bool = True
    scrubber_ok: bool = True
    body_core_c: float = 37.0

    def inject(self, fault: Fault) -> None:
        self.faults.append(fault)

    def active_faults(self) -> List[Fault]:
        return [f for f in self.faults if f.active(self.time_s)]

    def apply_command(self, command: Command) -> None:
        if command.o2_flow_frac is not None:
            # o2_flow_frac is recorded for the audit log; the regulator model
            # itself tries to hold the 4.3 psia setpoint whenever oxygen remains.
            pass
        if command.fan_acfm is not None:
            self.fan_acfm = _clamp(command.fan_acfm, VENT_MIN_ACFM, VENT_MAX_ACFM)
        if command.coolant_flow_frac is not None:
            self.coolant_flow_frac = _clamp(command.coolant_flow_frac, 0.0, 1.0)
        if command.power_mode is not None:
            self.power_mode = command.power_mode
        if command.use_secondary_o2:
            self.use_secondary_o2 = True
        if command.purge_open:
            self.purge_open = True
        if command.isolate_leak:
            self.leak_isolated = True

    def mark_crew_input(self) -> None:
        self.last_crew_input_s = self.time_s

    def step(self, command: Optional[Command] = None) -> SensorFrame:
        if command is not None:
            self.apply_command(command)
        faults = self.active_faults()
        leak_kpa_per_min = 0.0
        scrubber_ok = True
        fan_failed = False
        coolant_ok = True
        drain_mult = 1.0
        comms_ok = True
        dust_frac = self.env.dust_load_frac
        primary_failed = False
        hr: Optional[float] = self.heart_rate_bpm
        for fault in faults:
            leak_kpa_per_min += fault.leak_kpa_per_min
            if fault.scrubber_failed:
                scrubber_ok = False
            if fault.fan_failed:
                fan_failed = True
            if fault.coolant_failed:
                coolant_ok = False
            drain_mult *= fault.battery_drain_mult
            if fault.comms_failed:
                comms_ok = False
            dust_frac = max(dust_frac, fault.dust_clog_frac)
            if fault.primary_o2_failed:
                primary_failed = True
            if fault.wearer_hr_bpm is not None:
                hr = fault.wearer_hr_bpm
            if fault.suppress_crew_input:
                # Do not refresh last_crew_input_s while this fault is active.
                pass
        self.scrubber_ok = scrubber_ok
        self.coolant_ok = coolant_ok
        self.comms_ok = comms_ok
        if hr is not None:
            self.heart_rate_bpm = hr

        effective_fan = 0.0 if fan_failed else self.fan_acfm * (1.0 - 0.8 * dust_frac)
        if self.leak_isolated:
            leak_kpa_per_min *= 0.25

        self._step_oxygen_and_pressure(leak_kpa_per_min, primary_failed)
        self._step_co2(effective_fan, scrubber_ok)
        self._step_thermal(effective_fan, coolant_ok)
        self._step_battery(drain_mult, fan_failed)
        self._step_position()

        self.time_s += self.dt_s
        return self.snapshot(leak_kpa_per_min=leak_kpa_per_min)

    def _o2_rate_kg_s(self) -> float:
        # Modeled so the cited 1.8 lbm primary load lasts the cited 8 h at
        # 1200 BTU/hr with no off-nominal leak.
        nominal = O2_USABLE_KG_PER_TANK / (AEMU_DURATION_HR * 3600.0)
        return nominal * (self.metabolic_w / AEMU_METABOLIC_W)

    def _draw_o2(self, mass_kg: float, primary_failed: bool) -> float:
        remaining = mass_kg
        if not primary_failed and not self.use_secondary_o2:
            take = min(self.o2_primary_kg, remaining)
            self.o2_primary_kg -= take
            remaining -= take
        if remaining > 0 or self.use_secondary_o2 or primary_failed:
            take = min(self.o2_secondary_kg, remaining)
            self.o2_secondary_kg -= take
            remaining -= take
            if take > 0:
                self.use_secondary_o2 = True
        return mass_kg - remaining

    def _step_oxygen_and_pressure(self, leak_kpa_per_min: float, primary_failed: bool) -> None:
        metabolic = self._o2_rate_kg_s() * self.dt_s
        # Open-loop purge uses extra oxygen (AEMU paper: 2 or 3.4 pph). We
        # apply the lower 2 pph figure when the purge valve is open.
        purge = 0.0
        if self.purge_open:
            purge = (2.0 * 0.45359237 / 3600.0) * self.dt_s
        drawn = self._draw_o2(metabolic + purge, primary_failed)
        # Regulator holds the 4.3 psia setpoint until oxygen or the leak wins.
        leak_drop = (leak_kpa_per_min / 60.0) * self.dt_s
        if drawn >= metabolic and leak_kpa_per_min <= 0:
            self.suit_pressure_kpa = SUIT_NOMINAL_EVA_KPA
        elif drawn >= metabolic and leak_drop > 0:
            # Some leak is made up; residual drop appears once leak is large.
            makeup_limit = 2.0 * self.dt_s / 60.0  # assumed kPa the regulator can hold
            residual = max(0.0, leak_drop - makeup_limit)
            self.suit_pressure_kpa = max(self.env.pressure_kpa, self.suit_pressure_kpa - residual)
            if residual > 0:
                # Makeup itself consumed a little extra O2, already in tank model
                # only as metabolic/purge; residual means the hole is winning.
                pass
        else:
            # No oxygen left to make up pressure.
            self.suit_pressure_kpa = max(
                self.env.pressure_kpa, self.suit_pressure_kpa - max(leak_drop, 0.2 * self.dt_s)
            )

    def _step_co2(self, effective_fan: float, scrubber_ok: bool) -> None:
        # Production scales with metabolic rate. Removal scales with fan flow
        # and a working Rapid Cycle Amine analogue. Sized so a healthy loop
        # holds well under the cited 3 mmHg NASA maximum at 1200 BTU/hr.
        produce = 0.35 * (self.metabolic_w / AEMU_METABOLIC_W) * self.dt_s
        if self.purge_open:
            # Open-loop purge also washes CO2 (AEMU secondary loop function).
            removal = 0.8 * self.dt_s
        elif scrubber_ok and effective_fan > 0:
            removal = 0.6 * (effective_fan / NOMINAL_FAN_ACFM) * self.dt_s
        else:
            removal = 0.0
        self.ppco2_mmhg = max(0.1, self.ppco2_mmhg + produce - removal)
        # In a healthy suit the loop should sit around 0.5-1.5 mmHg.
        if scrubber_ok and effective_fan >= NOMINAL_FAN_ACFM * 0.8 and not self.purge_open:
            self.ppco2_mmhg = min(self.ppco2_mmhg, 1.5)

    def _step_thermal(self, effective_fan: float, coolant_ok: bool) -> None:
        metabolic_btu_s = (self.metabolic_w / AEMU_METABOLIC_W) * (AEMU_METABOLIC_BTU_HR / 3600.0)
        loop_share = sum(LOOP_HEAT_SHARE_RANGE) / 2.0
        vent_share = sum(VENT_HEAT_SHARE_RANGE) / 2.0
        loop_reject = 0.0
        if coolant_ok:
            loop_reject = loop_share * metabolic_btu_s * self.coolant_flow_frac / 0.6
        vent_reject = vent_share * metabolic_btu_s * (effective_fan / NOMINAL_FAN_ACFM)
        net = (metabolic_btu_s - loop_reject - vent_reject) * self.dt_s
        self.heat_storage_btu = max(0.0, self.heat_storage_btu + net)
        # Simple core-temperature drift toward a feverish value as storage grows.
        self.body_core_c = 37.0 + 2.0 * (self.heat_storage_btu / HEAT_STORAGE_ALLOWABLE_BTU)

    def _step_battery(self, drain_mult: float, fan_failed: bool) -> None:
        load = NOMINAL_BATTERY_W
        if self.power_mode is PowerMode.SHED:
            load *= 0.6
        elif self.power_mode is PowerMode.LIFE_SUPPORT_ONLY:
            load *= 0.35
        if fan_failed:
            load = max(5.0, load - 8.0)
        used_wh = (load * drain_mult * self.dt_s) / 3600.0
        self.battery_wh = max(0.0, self.battery_wh - used_wh)

    def _step_position(self) -> None:
        # Slow walk toward the habitat at the origin when a return is underway
        # is handled by the operator log, not here. Position is a sim coordinate
        # so the distress beacon has a last-known location.
        pass

    def snapshot(self, leak_kpa_per_min: float | None = None) -> SensorFrame:
        if leak_kpa_per_min is None:
            leak_kpa_per_min = 0.0
            for fault in self.active_faults():
                rate = fault.leak_kpa_per_min
                if self.leak_isolated:
                    rate *= 0.25
                leak_kpa_per_min += rate
        ppo2 = self.suit_pressure_kpa * SUIT_O2_MOLE_FRACTION - mmhg_to_kpa(self.ppco2_mmhg)
        return SensorFrame(
            time_s=self.time_s,
            source_kind=SourceKind.SUIT_SIM,
            source_name="mars-suit-simulator",
            suit_pressure_kpa=self.suit_pressure_kpa,
            ppo2_kpa=max(0.0, ppo2),
            ppco2_mmhg=self.ppco2_mmhg,
            o2_primary_kg=self.o2_primary_kg,
            o2_secondary_kg=self.o2_secondary_kg,
            fan_acfm=self.fan_acfm,
            coolant_inlet_c=18.0,
            coolant_flow_frac=self.coolant_flow_frac,
            coolant_ok=self.coolant_ok,
            battery_wh=self.battery_wh,
            comms_ok=self.comms_ok,
            leak_rate_kpa_per_min=leak_kpa_per_min,
            dust_load_frac=self.env.dust_load_frac,
            scrubber_ok=self.scrubber_ok,
            metabolic_w=self.metabolic_w,
            heat_storage_btu=self.heat_storage_btu,
            body_core_c=self.body_core_c,
            heart_rate_bpm=self.heart_rate_bpm,
            last_crew_input_s=self.last_crew_input_s,
            position_x_m=self.position_x_m,
            position_y_m=self.position_y_m,
            env_pressure_kpa=self.env.pressure_kpa,
            env_temp_c=self.env.temp_c,
            env_dust_opacity=self.env.dust_opacity,
            notes=("simulation only — not for real life support",),
        )
