from pathlib import Path

from mars_suit_operator.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_ask_offline(capsys):
    code = main(["ask", "What", "is", "Mars", "surface", "pressure?"])
    assert code == 0
    out = capsys.readouterr().out
    assert "6.36" in out
    assert "http" in out


def test_sim_nominal_runs():
    code = main(["sim", "nominal", "--duration", "5"])
    assert code == 0


def test_replay_pds_sample(capsys):
    code = main(
        [
            "replay",
            str(ROOT / "samples/logs/msl_rems_sol15_env_excerpt.csv"),
            "--map",
            str(ROOT / "samples/mappings/pds-rems-env.yaml"),
        ]
    )
    assert code == 0
    captured = capsys.readouterr()
    assert "rover_environment" in captured.out + captured.err
