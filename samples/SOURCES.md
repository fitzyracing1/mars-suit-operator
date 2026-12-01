# Sample logs and their sources

Nothing in this folder is spacesuit telemetry, and nothing here is invented
sensor data.

## `logs/msl_rems_sol15_env_excerpt.csv`

* What it is: a 20-row excerpt of named columns taken from the NASA Planetary
  Data System REMS ENV reduced data table for Curiosity sol 15.
* What it is not: a spacesuit, a cabin, or a complete archive product.
* Official product: `RME_398778086RNV00150000000_______PA.TAB`
  data set `MSL-M-REMS-4-ENVRDR-V1.0`, sol 15, start time 2012-08-20T23:44:27.610.
* Columns kept: `TIMESTAMP` (spacecraft clock seconds since noon 1 Jan 2000),
  `LMST`, `LTST`, `BOOM1_AIR_TEMP_K` and `BOOM2_AIR_TEMP_K` (kelvin),
  `BAROCAP_PRESSURE_1_PA` and `BAROCAP_PRESSURE_2_PA` (pascals). Fill values
  at or below -900 were left blank.
* Official files:
  * https://atmos.nmsu.edu/PDS/data/PDS4/msl_rems_bundle/data_calibrated/SOL_00001_00089/SOL00015/RME_398778086RNV00150000000_______PA.TAB
  * https://atmos.nmsu.edu/PDS/data/PDS4/msl_rems_bundle/data_calibrated/SOL_00001_00089/SOL00015/RME_398778086RNV00150000000_______PA.xml
  * https://pds-atmospheres.nmsu.edu/data_and_services/atmospheres_data/MARS/curiosity/rems.html
* License: NASA Planetary Data System archives are in the public domain.
  Cite NASA/PDS, the MSL REMS team, and Centro de Astrobiología as the
  data producers. The original table has 16,200 rows; this is only a short
  excerpt so the repository stays small. Use the URLs above for the full file.
* Mapping: `mappings/pds-rems-env.yaml`

## Curiosity REMS outreach weather (not committed as a bulk file)

The public JSON feed `https://mars.nasa.gov/rss/api/?feed=weather&category=msl&feedtype=json`
returned HTTP 200 when checked on 2026-11-30. It is produced by Centro de
Astrobiología and its own disclaimer says the file is for outreach only,
that other use is discouraged, and that scientific users should go to the
PDS. Pressure in that feed is in pascals. Fetch a short excerpt with:

```
mars-suit-operator fetch weather --out samples/logs/msl_weather_outreach.json
```

## ISS Live cabin telemetry (not committed as values)

The public Lightstreamer server at `https://push.lightstreamer.com` accepted
a TLCP 2.2 session for adapter set `ISSLIVE` (HTTP 200, a SessionId was
issued) when checked on 2026-11-30. Items such as `USLAB000058` (US Lab
cabin pressure, torr), `USLAB000055` (Lab ppCO2, torr) and `USLAB000053`
(Lab ppO2, torr) are International Space Station *cabin / habitat* readings.
They are not spacesuit readings and they are not a Mars suit. Try:

```
mars-suit-operator fetch iss --out samples/logs/iss_live_session.json
```

This command records whether a session opened. It does not invent item
values if a subscribe snapshot cannot be completed.

## Your own logs, including phone-robot ingest

Use a mapping YAML (see `mappings/user-jsonl.yaml`) to point the operator at
any CSV or JSONL file, including ingest output from
https://github.com/fitzyracing1/phone-robot. The mapping must set
`source_kind` honestly (`user_log`, `rover_environment`, `iss_cabin`, or
`suit_sim`).
