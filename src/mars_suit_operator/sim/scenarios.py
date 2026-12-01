"""Named fault-injection scenarios for the desktop simulator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from . import faults
from .environment import MarsEnvironment
from .suit import SuitSimulator


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    faults: List[faults.Fault]
    duration_s: float = 180.0


SCENARIOS = {
    "nominal": Scenario(
        name="nominal",
        description="A healthy 8-minute slice of a simulated EVA, no injected faults.",
        faults=[],
        duration_s=120.0,
    ),
    "leak": Scenario(
        name="leak",
        description="Rapid suit leak starting at 20 s.",
        faults=[faults.leak(start_s=20.0, rate_kpa_per_min=4.0)],
        duration_s=120.0,
    ),
    "scrubber": Scenario(
        name="scrubber",
        description="CO2 scrubber failure starting at 20 s.",
        faults=[faults.scrubber_failure(start_s=20.0)],
        duration_s=180.0,
    ),
    "coolant": Scenario(
        name="coolant",
        description="Coolant-loop loss starting at 15 s, at a high metabolic rate.",
        faults=[faults.coolant_loss(start_s=15.0)],
        duration_s=180.0,
    ),
    "battery": Scenario(
        name="battery",
        description="Accelerated battery drain against the return-to-habitat budget.",
        faults=[faults.battery_drain(start_s=5.0, mult=40.0)],
        duration_s=120.0,
    ),
    "unresponsive": Scenario(
        name="unresponsive",
        description="Wearer heart-rate proxy drops and crew input stops.",
        faults=[faults.unresponsive(start_s=15.0, hr_bpm=0.0)],
        duration_s=120.0,
    ),
    "low_o2": Scenario(
        name="low_o2",
        description="Primary oxygen fails so the remaining budget shrinks.",
        faults=[faults.primary_o2_failure(start_s=10.0)],
        duration_s=120.0,
    ),
}


def build(name: str, env: MarsEnvironment | None = None) -> SuitSimulator:
    if name not in SCENARIOS:
        known = ", ".join(sorted(SCENARIOS))
        raise KeyError(f"unknown scenario {name!r}; choose one of: {known}")
    scenario = SCENARIOS[name]
    sim = SuitSimulator(env=env or MarsEnvironment())
    if name == "coolant":
        sim.metabolic_w = sim.metabolic_w * (1600.0 / 1200.0)
    if name == "low_o2":
        # Leave only a thin primary remainder so the emergency trigger is prompt.
        sim.o2_primary_kg = 0.01
        sim.o2_secondary_kg = 0.05
    if name == "battery":
        sim.battery_wh = 15.0
    for fault in scenario.faults:
        sim.inject(fault)
    return sim
