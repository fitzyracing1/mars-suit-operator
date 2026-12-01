"""Command-line interface for the simulated Mars suit operator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .constants import DEFAULT_TIME_TO_HABITAT_S
from .frames import Command, PowerMode
from .ingest.fetch import fetch_iss_snapshot, fetch_msl_weather
from .ingest.mapping import load_mapping
from .ingest.readers import load_frames
from .ingest.replay import replay
from .ingest.watch import watch_file
from .knowledge.retrieve import format_hits, retrieve
from .operator.advisor import advise
from .operator.agent import Operator
from .operator.override import load_offswitch
from .sim.scenarios import SCENARIOS, build

DISCLAIMER = (
    "SIMULATION ONLY. This program is not a flight system, not a medical device, "
    "and must never be used to operate or advise real life-support equipment."
)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mars-suit-operator",
        description="Simulated AI operator for a Mars EVA suit. " + DISCLAIMER,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sim = sub.add_parser("sim", help="run a named fault-injection scenario")
    p_sim.add_argument("scenario", choices=sorted(SCENARIOS), nargs="?", default="nominal")
    p_sim.add_argument("--duration", type=float, default=None, help="seconds of simulated time")
    p_sim.add_argument("--time-to-habitat", type=float, default=DEFAULT_TIME_TO_HABITAT_S)
    p_sim.add_argument("--log", type=Path, default=None, help="write the event log as JSONL")
    p_sim.add_argument("--override", action="store_true", help="latch a human hold at t=0")
    p_sim.set_defaults(func=_cmd_sim)

    p_replay = sub.add_parser("replay", help="replay a CSV or JSONL log")
    p_replay.add_argument("log_path", type=Path)
    p_replay.add_argument("--map", type=Path, required=True, help="column mapping YAML")
    p_replay.add_argument("--time-to-habitat", type=float, default=DEFAULT_TIME_TO_HABITAT_S)
    p_replay.set_defaults(func=_cmd_replay)

    p_watch = sub.add_parser("watch", help="tail a growing CSV or JSONL log")
    p_watch.add_argument("log_path", type=Path)
    p_watch.add_argument("--map", type=Path, required=True)
    p_watch.add_argument("--poll", type=float, default=0.5)
    p_watch.add_argument("--max-idle", type=int, default=None)
    p_watch.set_defaults(func=_cmd_watch)

    p_ask = sub.add_parser("ask", help="answer a question from the cited notes (offline)")
    p_ask.add_argument("question", nargs="+")
    p_ask.add_argument("--llm", action="store_true", help="also call an optional LLM advisor")
    p_ask.set_defaults(func=_cmd_ask)

    p_fetch = sub.add_parser("fetch", help="download a public log excerpt")
    p_fetch.add_argument("source", choices=["weather", "iss"])
    p_fetch.add_argument("--out", type=Path, required=True)
    p_fetch.set_defaults(func=_cmd_fetch)

    args = parser.parse_args(argv)
    print(DISCLAIMER, file=sys.stderr)
    return args.func(args)


def _make_operator(args: argparse.Namespace) -> Operator:
    habitat = getattr(args, "time_to_habitat", DEFAULT_TIME_TO_HABITAT_S)
    op = Operator(time_to_habitat_s=habitat, offswitch=load_offswitch())
    return op


def _cmd_sim(args: argparse.Namespace) -> int:
    sim = build(args.scenario)
    duration = args.duration if args.duration is not None else SCENARIOS[args.scenario].duration_s
    op = _make_operator(args)
    if args.override:
        op.override.engage(Command(source="human", power_mode=PowerMode.NOMINAL), "human hold")
    ticks = int(duration / sim.dt_s)
    last = None
    for _ in range(ticks):
        frame = sim.snapshot()
        last = op.tick(frame)
        sim.step(last.command)
    assert last is not None
    print(_summary(last, events=len(op.log.events)))
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        with args.log.open("w", encoding="utf-8") as handle:
            op.log.write_jsonl(handle)
        print(f"wrote event log {args.log}")
    return 0


def _cmd_replay(args: argparse.Namespace) -> int:
    mapping = load_mapping(args.map)
    print(
        f"Replaying {args.log_path} as {mapping.source_kind} ({mapping.source_name}).",
        file=sys.stderr,
    )
    op = _make_operator(args)
    results = replay(args.log_path, mapping, operator=op)
    if not results:
        print("no records")
        return 1
    print(_summary(results[-1], events=len(op.log.events), n=len(results)))
    print(results[-1].briefing)
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    mapping = load_mapping(args.map)
    print(
        f"Watching {args.log_path} as {mapping.source_kind} ({mapping.source_name}).",
        file=sys.stderr,
    )
    op = _make_operator(args)
    try:
        for result in watch_file(
            args.log_path,
            mapping,
            operator=op,
            poll_s=args.poll,
            max_idle_polls=args.max_idle,
        ):
            print(_summary(result, events=len(op.log.events)))
    except KeyboardInterrupt:
        return 0
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    question = " ".join(args.question)
    hits = retrieve(question)
    print(format_hits(hits))
    if args.llm:
        from .frames import SensorFrame, SourceKind

        frame = SensorFrame(
            time_s=0.0,
            source_kind=SourceKind.UNKNOWN,
            source_name="ask",
        )
        print("\n" + advise(frame, Command(), use_llm=True, question=question))
    return 0


def _cmd_fetch(args: argparse.Namespace) -> int:
    if args.source == "weather":
        info = fetch_msl_weather(args.out)
    else:
        info = fetch_iss_snapshot(args.out)
    print(json.dumps(info, indent=2, default=str))
    return 0


def _summary(result, events: int = 0, n: int = 1) -> str:
    frame = result.frame
    cmd = result.command
    pressure = (
        f"{frame.suit_pressure_kpa:.2f} kPa" if frame.suit_pressure_kpa is not None else "n/a"
    )
    co2 = f"{frame.ppco2_mmhg:.2f} mmHg" if frame.ppco2_mmhg is not None else "n/a"
    env = f"{frame.env_pressure_kpa:.3f} kPa env" if frame.env_pressure_kpa is not None else ""
    return (
        f"t={frame.time_s:.0f}s {frame.source_kind.value} pressure={pressure} "
        f"ppCO2={co2} {env} alert={cmd.alert_level.value} "
        f"source={cmd.source} return={cmd.recommend_return} "
        f"emergency={result.emergency} ticks={n} events={events}"
    )


# Keep load_frames imported for tests that patch the CLI module surface.
_ = load_frames
