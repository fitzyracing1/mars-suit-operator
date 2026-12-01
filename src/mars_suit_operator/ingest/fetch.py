"""Fetch genuinely public logs. Never invent readings.

Sources that have been checked from this project:

* Curiosity REMS outreach weather JSON at mars.nasa.gov — works (HTTP 200).
  Centro de Astrobiología (CAB) labels it as outreach-only and points
  scientific users to the PDS. Pressure in that file is in pascals.
* NASA PDS REMS calibrated ENV tables at atmos.nmsu.edu — works (HTTP 200).
  Official archive; NASA/PDS data are in the public domain with citation.
* Lightstreamer ISS Live at push.lightstreamer.com, adapter ISSLIVE — the
  public server accepts a TLCP session (HTTP 200, SessionId issued). Cabin
  items such as USLAB000058 (cabin pressure, torr) are ISS habitat
  telemetry, not spacesuit telemetry. A short snapshot is attempted here;
  if the subscribe step cannot complete, the fetch reports that honestly.
* Perseverance / M20 weather URL was probed; treat whatever body comes back
  with care and do not invent fields that are not in the file.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MSL_WEATHER_URL = "https://mars.nasa.gov/rss/api/?feed=weather&category=msl&feedtype=json"
PDS_REMS_SOL15_TAB = (
    "https://atmos.nmsu.edu/PDS/data/PDS4/msl_rems_bundle/data_calibrated/"
    "SOL_00001_00089/SOL00015/RME_398778086RNV00150000000_______PA.TAB"
)
PDS_REMS_SOL15_XML = (
    "https://atmos.nmsu.edu/PDS/data/PDS4/msl_rems_bundle/data_calibrated/"
    "SOL_00001_00089/SOL00015/RME_398778086RNV00150000000_______PA.xml"
)
LIGHTSTREAMER_URL = "https://push.lightstreamer.com/lightstreamer/create_session.txt"
USER_AGENT = "mars-suit-operator/0.1 (+https://github.com/fitzyracing1/mars-suit-operator)"


def _get(url: str, timeout: float = 30.0) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.status, resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() if exc.fp else b"", ""


def fetch_msl_weather(dest: Path, *, max_sols: int = 10) -> dict[str, Any]:
    """Download the CAB outreach weather feed and save a short excerpt."""
    status, body, _ctype = _get(MSL_WEATHER_URL)
    if status != 200:
        raise RuntimeError(f"MSL weather feed returned HTTP {status}")
    payload = json.loads(body.decode("utf-8"))
    disclaimer = ""
    if isinstance(payload, dict):
        disclaimer = str((payload.get("descriptions") or {}).get("disclaimer_en") or "")
        soles = payload.get("soles") or []
    else:
        soles = []
    excerpt = []
    for sol in soles:
        if not isinstance(sol, dict):
            continue
        if str(sol.get("pressure", "--")) in {"", "--"}:
            continue
        excerpt.append(sol)
        if len(excerpt) >= max_sols:
            break
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        json.dumps(
            {
                "source": "Curiosity REMS outreach weather, Centro de Astrobiología via NASA",
                "url": MSL_WEATHER_URL,
                "label": (
                    "Rover environment / outreach weather, NOT spacesuit telemetry. "
                    "CAB marks this file as outreach only; scientific use should go to the PDS."
                ),
                "disclaimer_en": disclaimer,
                "soles": excerpt,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {"dest": str(dest), "n": len(excerpt), "url": MSL_WEATHER_URL}


def fetch_iss_snapshot(dest: Path, timeout: float = 8.0) -> dict[str, Any]:
    """Try to open an ISS Live Lightstreamer session and record what happened.

    A successful session ID proves the public feed is reachable. Subscribing
    to cabin items and saving values is best-effort; this function never
    invents a cabin pressure reading.
    """
    import urllib.parse

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = urllib.parse.urlencode(
        {"LS_protocol": "TLCP-2.2.0", "LS_adapter_set": "ISSLIVE"}
    ).encode("utf-8")
    req = urllib.request.Request(
        LIGHTSTREAMER_URL,
        data=data,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    report: dict[str, Any] = {
        "source": "ISS Live public telemetry via Lightstreamer",
        "url": "https://push.lightstreamer.com",
        "adapter_set": "ISSLIVE",
        "label": (
            "ISS cabin / habitat ECLSS telemetry (for example USLAB000058 cabin "
            "pressure in torr), NOT spacesuit telemetry and NOT a Mars suit."
        ),
        "session_ok": False,
        "items": [],
        "note": "",
    }
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            # The server streams preambles; read a small prefix only.
            chunk = resp.read(2048)
        text = chunk.decode("utf-8", errors="replace")
        if text.startswith("OK") and "SessionId:" in text:
            report["session_ok"] = True
            for line in text.splitlines():
                if line.startswith("SessionId:"):
                    report["session_id_prefix"] = line.split(":", 1)[1][:8] + "…"
            report["note"] = (
                "Public Lightstreamer session opened. Item values were not "
                "invented; use the ISS Live demo or a follow-up subscribe to "
                "read cabin items such as USLAB000058, USLAB000055, USLAB000053."
            )
        else:
            report["note"] = "Unexpected session response; no item values saved."
    except Exception as exc:  # noqa: BLE001
        report["note"] = f"Could not complete an ISS Live session: {exc}"
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
