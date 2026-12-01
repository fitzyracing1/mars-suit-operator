from mars_suit_operator.frames import Command, SensorFrame, SourceKind
from mars_suit_operator.operator.advisor import advise, brief
from mars_suit_operator.operator.agent import Operator
from mars_suit_operator.operator.safety import SafetyCore


def test_advisor_cannot_change_command():
    frame = SensorFrame(
        time_s=0,
        source_kind=SourceKind.SUIT_SIM,
        source_name="test",
        suit_pressure_kpa=20.0,
        ppco2_mmhg=4.0,
    )
    cmd = SafetyCore().evaluate(frame)
    original = cmd.recommend_abort, cmd.fan_acfm, cmd.alert_level
    text = advise(frame, cmd, use_llm=False)
    assert "simulation" in text.lower()
    assert (cmd.recommend_abort, cmd.fan_acfm, cmd.alert_level) == original
    assert "3 mmHg" in text or "ppCO2" in text


def test_brief_labels_rover_environment():
    frame = SensorFrame(
        time_s=0,
        source_kind=SourceKind.ROVER_ENVIRONMENT,
        source_name="rems",
        env_pressure_kpa=0.75,
    )
    text = brief(frame, Command())
    assert "not spacesuit" in text.lower() or "rover_environment" in text


def test_emergency_wins_over_routine_safety_when_no_override():
    op = Operator()
    frame = SensorFrame(
        time_s=5,
        source_kind=SourceKind.SUIT_SIM,
        source_name="test",
        suit_pressure_kpa=20.0,
        ppco2_mmhg=0.5,
        o2_primary_kg=0.5,
        o2_secondary_kg=0.5,
        leak_rate_kpa_per_min=4.0,
        battery_wh=200.0,
        position_x_m=1.0,
        position_y_m=2.0,
    )
    result = op.tick(frame)
    assert result.emergency is True
    assert result.command.source == "emergency"
    assert result.command.send_distress is True
