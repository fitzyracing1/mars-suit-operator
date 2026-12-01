from pathlib import Path

from mars_suit_operator.frames import SourceKind
from mars_suit_operator.ingest.mapping import load_mapping
from mars_suit_operator.ingest.readers import load_frames
from mars_suit_operator.ingest.replay import replay
from mars_suit_operator.ingest.watch import watch_file
from mars_suit_operator.operator.agent import Operator

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_pds_excerpt_is_rover_environment_not_suit():
    mapping = load_mapping(SAMPLES / "mappings/pds-rems-env.yaml")
    frames = load_frames(SAMPLES / "logs/msl_rems_sol15_env_excerpt.csv", mapping)
    assert len(frames) == 20
    assert all(f.source_kind is SourceKind.ROVER_ENVIRONMENT for f in frames)
    # At least some rows have ambient pressure in kPa around 0.75 (756 Pa).
    pressures = [f.env_pressure_kpa for f in frames if f.env_pressure_kpa is not None]
    assert pressures
    assert all(0.5 < p < 1.2 for p in pressures)
    # Never treat environment as suit pressure.
    assert all(f.suit_pressure_kpa is None for f in frames)
    temps = [f.env_temp_c for f in frames if f.env_temp_c is not None]
    assert temps
    assert all(t < -20 for t in temps)


def test_fill_values_are_not_invented():
    mapping = load_mapping(SAMPLES / "mappings/pds-rems-env.yaml")
    frames = load_frames(SAMPLES / "logs/msl_rems_sol15_env_excerpt.csv", mapping)
    # First excerpt row had barocap 1 as a fill value; after mapping, a valid
    # barocap 2 value may still be present, but no -999-like ghosts.
    for frame in frames:
        if frame.env_pressure_kpa is not None:
            assert frame.env_pressure_kpa > 0


def test_replay_environment_log_does_not_declare_suit_emergency():
    mapping = load_mapping(SAMPLES / "mappings/pds-rems-env.yaml")
    results = replay(SAMPLES / "logs/msl_rems_sol15_env_excerpt.csv", mapping)
    assert results
    assert all(r.emergency is False for r in results)
    assert "rover_environment" in results[0].briefing or "environment" in results[0].briefing


def test_user_jsonl_replay_sees_falling_suit_pressure():
    mapping = load_mapping(SAMPLES / "mappings/user-jsonl.yaml")
    results = replay(FIXTURES / "user_suit.jsonl", mapping)
    assert results[0].frame.source_kind is SourceKind.USER_LOG
    assert results[-1].emergency is True
    assert results[-1].command.isolate_leak is True or results[-1].command.recommend_return


def test_iss_fixture_is_labeled_cabin():
    mapping = load_mapping(SAMPLES / "mappings/iss-cabin.yaml")
    frames = load_frames(FIXTURES / "iss_cabin_fixture.jsonl", mapping)
    assert all(f.source_kind is SourceKind.ISS_CABIN for f in frames)
    assert all(f.suit_pressure_kpa is None for f in frames)
    assert frames[0].cabin_pressure_torr == 746


def test_watch_growing_jsonl(tmp_path: Path):
    mapping = load_mapping(SAMPLES / "mappings/iss-cabin.yaml")
    path = tmp_path / "cabin.jsonl"
    path.write_text(
        '{"time_s": 0, "cabin_pressure_torr": 746, "cabin_ppco2_torr": 2.4}\n',
        encoding="utf-8",
    )
    # Pre-write the second line, then watch with a short idle limit so the
    # test does not hang. A second write happens via the first poll's file
    # already containing one row; we append after creating the iterator by
    # writing both rows first and using max_idle_polls.
    path.write_text(
        '{"time_s": 0, "cabin_pressure_torr": 746, "cabin_ppco2_torr": 2.4}\n'
        '{"time_s": 5, "cabin_pressure_torr": 747, "cabin_ppco2_torr": 2.5}\n',
        encoding="utf-8",
    )
    op = Operator()
    results = list(watch_file(path, mapping, operator=op, poll_s=0.01, max_idle_polls=3))
    assert len(results) == 2
    assert results[0].frame.cabin_pressure_torr == 746
    assert results[1].frame.cabin_pressure_torr == 747
