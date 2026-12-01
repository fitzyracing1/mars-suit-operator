from mars_suit_operator.constants import (
    HEART_RATE_UNRESPONSIVE_BPM,
    HEAT_STORAGE_EMERGENCY_BTU,
    PPCO2_MAX_MMHG,
    SUIT_SOR_BACKUP_KPA,
)
from mars_suit_operator.frames import AlertLevel, Command, PowerMode, SensorFrame, SourceKind
from mars_suit_operator.operator.agent import Operator
from mars_suit_operator.operator.emergency import (
    ACTION_DISTRESS_BEACON,
    ACTION_ISOLATE_LEAK,
    ACTION_PURGE_OR_SECONDARY,
    ACTION_RETURN_GUIDANCE,
    ACTION_SHED_POWER,
    PRIORITY_ORDER,
    TRIGGER_BATTERY,
    TRIGGER_CO2,
    TRIGGER_HEAT,
    TRIGGER_LEAK,
    TRIGGER_LOW_O2,
    TRIGGER_UNRESPONSIVE,
    EmergencyCore,
)
from mars_suit_operator.operator.override import ManualOverride
from mars_suit_operator.sim.scenarios import build


def _frame(**kwargs):
    base = dict(
        time_s=30.0,
        source_kind=SourceKind.SUIT_SIM,
        source_name="test",
        suit_pressure_kpa=29.65,
        ppco2_mmhg=0.8,
        o2_primary_kg=0.7,
        o2_secondary_kg=0.8,
        fan_acfm=5.0,
        coolant_flow_frac=0.6,
        coolant_ok=True,
        battery_wh=300.0,
        comms_ok=True,
        scrubber_ok=True,
        heat_storage_btu=10.0,
        heart_rate_bpm=90.0,
        last_crew_input_s=30.0,
        position_x_m=250.0,
        position_y_m=80.0,
        leak_rate_kpa_per_min=0.0,
    )
    base.update(kwargs)
    return SensorFrame(**base)


def _run_until_emergency(scenario: str, ticks: int = 180, habitat_s: float = 1800.0):
    sim = build(scenario)
    op = Operator(time_to_habitat_s=habitat_s)
    last = None
    for _ in range(ticks):
        last = op.tick(sim.snapshot())
        sim.step(last.command)
        if last.emergency:
            return last, op
    return last, op


def test_priority_order_is_documented_sequence():
    assert PRIORITY_ORDER == (
        ACTION_PURGE_OR_SECONDARY,
        ACTION_ISOLATE_LEAK,
        ACTION_SHED_POWER,
        ACTION_RETURN_GUIDANCE,
        ACTION_DISTRESS_BEACON,
    )


def test_leak_emergency_isolates_purges_and_beacons():
    core = EmergencyCore()
    frame = _frame(leak_rate_kpa_per_min=3.0, suit_pressure_kpa=SUIT_SOR_BACKUP_KPA - 1)
    state, cmd = core.evaluate(frame)
    assert state.active
    assert TRIGGER_LEAK in state.triggers
    assert state.actions == [
        a
        for a in PRIORITY_ORDER
        if a
        in {
            ACTION_PURGE_OR_SECONDARY,
            ACTION_ISOLATE_LEAK,
            ACTION_SHED_POWER,
            ACTION_RETURN_GUIDANCE,
            ACTION_DISTRESS_BEACON,
        }
    ]
    assert cmd is not None
    assert cmd.purge_open is True
    assert cmd.use_secondary_o2 is True
    assert cmd.isolate_leak is True
    assert cmd.power_mode is PowerMode.LIFE_SUPPORT_ONLY
    assert cmd.send_distress is True
    assert "250" in (cmd.beacon_message or "")
    assert cmd.consumables_countdown_s is not None
    assert any(e.kind == "emergency_beacon" for e in core.log.events)
    assert any(e.kind == "emergency_guidance" for e in core.log.events)


def test_scrubber_emergency():
    core = EmergencyCore()
    frame = _frame(scrubber_ok=False, ppco2_mmhg=PPCO2_MAX_MMHG + 0.5)
    state, cmd = core.evaluate(frame)
    assert TRIGGER_CO2 in state.triggers
    assert cmd is not None
    assert cmd.purge_open is True
    assert cmd.recommend_return is True
    assert ACTION_PURGE_OR_SECONDARY in state.actions
    assert ACTION_DISTRESS_BEACON in state.actions


def test_low_o2_emergency():
    core = EmergencyCore()
    frame = _frame(o2_primary_kg=0.01, o2_secondary_kg=0.01)
    state, cmd = core.evaluate(frame, time_to_habitat_s=1800)
    assert TRIGGER_LOW_O2 in state.triggers
    assert cmd is not None
    assert cmd.use_secondary_o2 is True
    assert cmd.recommend_return is True


def test_heat_emergency():
    core = EmergencyCore()
    frame = _frame(coolant_ok=False, heat_storage_btu=HEAT_STORAGE_EMERGENCY_BTU + 1)
    state, cmd = core.evaluate(frame)
    assert TRIGGER_HEAT in state.triggers
    assert cmd is not None
    assert cmd.power_mode is PowerMode.LIFE_SUPPORT_ONLY
    assert cmd.coolant_flow_frac == 1.0


def test_battery_vs_return_budget():
    core = EmergencyCore()
    frame = _frame(battery_wh=5.0)
    state, cmd = core.evaluate(frame, time_to_habitat_s=1800)
    assert TRIGGER_BATTERY in state.triggers
    assert cmd is not None
    assert cmd.power_mode is PowerMode.LIFE_SUPPORT_ONLY
    assert cmd.consumables_countdown_s is not None
    assert cmd.consumables_countdown_s < 1800


def test_unresponsive_heart_rate_proxy():
    core = EmergencyCore()
    frame = _frame(
        heart_rate_bpm=HEART_RATE_UNRESPONSIVE_BPM - 1, last_crew_input_s=0.0, time_s=200
    )
    state, cmd = core.evaluate(frame)
    assert TRIGGER_UNRESPONSIVE in state.triggers
    assert cmd is not None
    assert cmd.send_distress is True


def test_unresponsive_not_invented_on_environment_logs():
    core = EmergencyCore()
    frame = SensorFrame(
        time_s=200.0,
        source_kind=SourceKind.ROVER_ENVIRONMENT,
        source_name="rems",
        env_pressure_kpa=0.75,
        env_temp_c=-70.0,
    )
    state, cmd = core.evaluate(frame)
    assert TRIGGER_UNRESPONSIVE not in state.triggers
    assert state.active is False
    assert cmd is None


def test_fault_injection_leak_scenario():
    last, op = _run_until_emergency("leak", ticks=80)
    assert last is not None and last.emergency
    assert any("leak" in t or "pressure" in t for t in op.emergency.state.triggers)
    assert any(e.kind.startswith("emergency") for e in op.log.events)


def test_fault_injection_scrubber_scenario():
    last, op = _run_until_emergency("scrubber", ticks=200)
    assert last is not None and last.emergency
    assert TRIGGER_CO2 in op.emergency.state.triggers


def test_fault_injection_coolant_scenario():
    last, op = _run_until_emergency("coolant", ticks=200)
    assert last is not None and last.emergency
    assert TRIGGER_HEAT in op.emergency.state.triggers


def test_fault_injection_battery_scenario():
    last, op = _run_until_emergency("battery", ticks=80, habitat_s=1800)
    assert last is not None and last.emergency
    assert TRIGGER_BATTERY in op.emergency.state.triggers


def test_fault_injection_unresponsive_scenario():
    last, op = _run_until_emergency("unresponsive", ticks=80)
    assert last is not None and last.emergency
    assert TRIGGER_UNRESPONSIVE in op.emergency.state.triggers


def test_fault_injection_low_o2_scenario():
    last, op = _run_until_emergency("low_o2", ticks=80, habitat_s=1800)
    assert last is not None and last.emergency
    assert TRIGGER_LOW_O2 in op.emergency.state.triggers


def test_manual_override_wins_over_emergency():
    op = Operator()
    op.override.engage(
        Command(source="human", purge_open=False, use_secondary_o2=False, o2_flow_frac=0.1),
        reason="wearer holds the valves",
        time_s=0.0,
    )
    frame = _frame(leak_rate_kpa_per_min=4.0, suit_pressure_kpa=20.0)
    result = op.tick(frame)
    assert result.emergency is True
    assert result.override_latched is True
    assert result.ai_blocked is True
    assert result.command.source == "human"
    assert result.command.purge_open is False
    assert result.command.o2_flow_frac == 0.1
    # Alerts and beacon text still surface so the wearer can see them.
    assert result.command.alert_level is AlertLevel.EMERGENCY
    assert result.command.beacon_message
    assert any(e.kind == "emergency_declared" for e in op.log.events)


def test_ai_cannot_release_override():
    override = ManualOverride()
    override.engage(Command(source="human"), "hold")
    try:
        override.try_ai_release()
        raise AssertionError("expected OverrideError")
    except Exception as exc:
        assert "cannot release" in str(exc).lower()
    override.release("human reset")
    assert override.latched is False
