from mars_suit_operator.constants import PPCO2_MAX_MMHG, SUIT_SOR_BACKUP_KPA
from mars_suit_operator.frames import AlertLevel, SensorFrame, SourceKind
from mars_suit_operator.operator.safety import SafetyCore


def _frame(**kwargs):
    base = dict(
        time_s=10.0,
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
    )
    base.update(kwargs)
    return SensorFrame(**base)


def test_nominal_is_nominal():
    cmd = SafetyCore().evaluate(_frame())
    assert cmd.alert_level is AlertLevel.NOMINAL
    assert cmd.recommend_abort is False
    assert cmd.source == "safety"


def test_high_co2_raises_fan_and_return():
    cmd = SafetyCore().evaluate(_frame(ppco2_mmhg=PPCO2_MAX_MMHG + 0.2))
    assert cmd.recommend_return is True
    assert cmd.fan_acfm >= 8.0
    assert any("3 mmHg" in a for a in cmd.alerts)


def test_low_pressure_uses_secondary():
    cmd = SafetyCore().evaluate(_frame(suit_pressure_kpa=SUIT_SOR_BACKUP_KPA - 0.1))
    assert cmd.use_secondary_o2 is True
    assert cmd.recommend_abort is True
