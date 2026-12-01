# mars-suit-operator

A **desktop simulation** of an AI operator for a Mars EVA (spacewalk) suit.

The operator reads sensors on every tick, a **rule-based safety core** decides
routine adjustments, and an **emergency mode** can take a fixed list of
actions if something is going badly wrong. A **latching human override**
always wins: the wearer can hold or change the valves, and the AI cannot
reset that latch. You can also point the same operator at a **real public
log** (rover weather, ISS cabin telemetry, or your own CSV/JSONL) instead of
the simulator.

## This is a simulation. It is not a spacesuit.

**Do not use this program to operate, test, or advise real life-support
equipment, a real spacesuit, a medical device, or an emergency response.**
It will not keep anyone alive. The numbers that come from public NASA papers
are cited; the clockwork that moves them around is a teaching model. Fault
scenarios, heart-rate "unresponsive" checks, and distress beacons are
software demos, not flight procedures.

## Install

```bash
python -m pip install -e ".[dev]"
```

Optional extras, if you already use those repositories:

```bash
python -m pip install -e ".[offswitch,onepass]"
```

- [offswitch](https://github.com/fitzyracing1/offswitch) — a latching kill
  switch the AI can only read; a human resets it.
- [onepass](https://github.com/fitzyracing1/onepass) — optional one-call
  language-model advisor for plain-English explanations. The advisor cannot
  move a valve.

## Quick start

```bash
# A healthy slice of a simulated EVA
mars-suit-operator sim nominal --duration 30

# Inject a leak and write the event log
mars-suit-operator sim leak --log /tmp/eva.jsonl

# Ask the cited knowledge notes (offline, no API key)
mars-suit-operator ask "What is NASA's maximum suit CO2 in mmHg?"

# Replay real Curiosity REMS environment data (not suit data)
mars-suit-operator replay samples/logs/msl_rems_sol15_env_excerpt.csv \
  --map samples/mappings/pds-rems-env.yaml
```

On a phone, long-press a GitHub link and choose "Open in browser."

## How a tick works

1. Read a sensor frame from the simulator or from a log. Missing fields stay
   empty; they are never invented.
2. If an optional off switch is killed, the AI does not actuate.
3. The emergency core and the safety core both look at the frame.
4. An optional language-model advisor may explain the status. It cannot
   change a command.
5. If a human override is latched, the wearer's actuators win. Alerts and
   the distress text still appear in the log so the wearer can see them.
6. Otherwise an emergency command wins over routine safety commands.

## Emergency mode

Emergency mode is deterministic. It is still only a simulation.

**Triggers**

- Rapid pressure drop or a leak (including suit pressure at or below the
  cited 3.6 psid secondary-regulator backup setpoint)
- CO2 rising to NASA's cited 3 mmHg maximum, or a reported scrubber failure
- Low oxygen relative to the time needed to return to the habitat, plus a
  toolkit margin
- Overheating or coolant-loop loss (heat storage approaching the cited
  300 BTU allowable crew load)
- Battery remaining below the return-trip budget, plus a toolkit margin
- Wearer unresponsive, using a heart-rate *proxy* and/or no crew input for a
  toolkit timeout. This is not a medical device. Log files that do not
  include those columns will not invent an unresponsive wearer.

**Actions, in this priority order**

1. Open the purge path and/or switch to secondary oxygen
2. Isolate the leak
3. Shed power to life support only
4. Return-to-habitat guidance, with a consumables countdown
5. A distress beacon message that includes the last known position

Every declared emergency, trigger, action, guidance line, and beacon message
is written to an append-only event log. A human can still latch an override
and hold the valves. Clearing emergency mode or the override takes the
phrase `human reset`.

Try the built-in fault-injection scenarios: `leak`, `scrubber`, `coolant`,
`battery`, `low_o2`, `unresponsive`, and `nominal`.

## Watch and replay real logs

The operator can ingest **real** logs instead of the simulator.

```bash
mars-suit-operator replay path/to/file.csv --map samples/mappings/pds-rems-env.yaml
mars-suit-operator watch path/to/growing.jsonl --map samples/mappings/user-jsonl.yaml
```

Mappings are YAML (a small built-in subset, no extra packages). Each mapping
must set `source_kind` honestly:

- `suit_sim` — this project's simulator
- `rover_environment` — Mars rover weather or REMS/MEDA data
- `iss_cabin` — ISS habitat / cabin readings
- `user_log` — your own sensors, including ingest output from
  [phone-robot](https://github.com/fitzyracing1/phone-robot)

Rover pressure is ambient Mars atmosphere, not suit pressure. ISS cabin
oxygen and CO2 are habitat readings, not a spacesuit. See
[samples/SOURCES.md](samples/SOURCES.md) for what was checked, what was
committed, and how it may be reused.

Public sources checked on 30 November 2026 (America/New_York):

- NASA PDS Curiosity REMS ENV table for sol 15 — HTTP 200, excerpt committed
- CAB/NASA Curiosity outreach weather JSON — HTTP 200; fetch with
  `mars-suit-operator fetch weather` (the feed itself discourages
  non-outreach use and points scientists to the PDS)
- Lightstreamer ISS Live (`push.lightstreamer.com`, adapter `ISSLIVE`) —
  a public TLCP session opened (HTTP 200). Cabin items such as USLAB000058
  are ISS habitat telemetry. `fetch iss` records whether a session opened
  and does not invent item values.

## What the numbers are

Cited public figures used as setpoints or environment defaults include:

- Mars mean surface pressure 6.36 mbar (0.636 kPa), seasonal 4.0–8.7 mbar —
  [NASA NSSDC Mars Fact Sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html)
- Temperature ranges from that fact sheet and from
  [NASA Science Mars Facts](https://science.nasa.gov/mars/facts/)
- Surface dose equivalent about 0.65 mSv/day, with MSL RAD 0.64 mSv/day at
  Gale cited in
  [Simonsen 2024, NTRS 20240009831](https://ntrs.nasa.gov/citations/20240009831)
- Phoenix perchlorate about 0.5 wt% —
  [Archer et al., NTRS 20190028297](https://ntrs.nasa.gov/citations/20190028297)
- xEMU nominal EVA pressure 4.3 psia (29.6 kPa), 100% oxygen; secondary
  backup 3.6 psid; DCS / reduced-prebreathe 8.2 psid —
  [Ogilvie and Campbell, NTRS 20230007781](https://ntrs.nasa.gov/citations/20230007781)
- NASA CO2 maximum 3 mmHg —
  [ICES 2025 xEMU vacuum paper, NTRS 20250003966](https://ntrs.nasa.gov/citations/20250003966)
- AEMU 8 h at 1200 BTU/hr, 1.8 lbm usable oxygen per tank at 3000 psia,
  fan 3–8 acfm (nominal 4.5–6), 300 BTU heat-storage sizing —
  [Barnes et al., NTRS 20120009158](https://ntrs.nasa.gov/citations/20120009158)

Toolkit *policy* thresholds (caution bands, return-time margins, the
heart-rate proxy floor) are labeled in the code as this project's policy,
not official NASA abort limits. Battery watt-hours are a modeling
assumption: an 8-hour energy budget, not an official xEMU battery
specification.

The knowledge notes under `src/mars_suit_operator/knowledge/notes/` keep
those citations for the `ask` command.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check src tests
ruff format src tests
pytest
```

## License

MIT. Copyright (c) 2026 Joshua Almeida.
