from mars_suit_operator.constants import PPCO2_MAX_MMHG, SUIT_NOMINAL_EVA_KPA
from mars_suit_operator.sim.environment import MarsEnvironment
from mars_suit_operator.sim.faults import leak, scrubber_failure
from mars_suit_operator.sim.suit import SuitSimulator


def test_nominal_holds_pressure_and_co2():
    sim = SuitSimulator()
    for _ in range(60):
        frame = sim.step()
    assert abs(frame.suit_pressure_kpa - SUIT_NOMINAL_EVA_KPA) < 0.2
    assert frame.ppco2_mmhg < PPCO2_MAX_MMHG
    assert frame.source_kind.value == "suit_sim"
    assert "simulation only" in " ".join(frame.notes).lower()


def test_leak_drops_pressure():
    sim = SuitSimulator()
    sim.inject(leak(start_s=0.0, rate_kpa_per_min=6.0))
    start = sim.snapshot().suit_pressure_kpa
    for _ in range(60):
        frame = sim.step()
    assert frame.leak_rate_kpa_per_min == 6.0
    assert frame.suit_pressure_kpa < start - 0.5


def test_scrubber_failure_raises_co2():
    sim = SuitSimulator()
    sim.inject(scrubber_failure(start_s=0.0))
    start = sim.snapshot().ppco2_mmhg
    for _ in range(90):
        frame = sim.step()
    assert frame.scrubber_ok is False
    assert frame.ppco2_mmhg > start + 1.0


def test_environment_defaults_are_cited_mean():
    env = MarsEnvironment()
    assert abs(env.pressure_kpa - 0.636) < 1e-9
