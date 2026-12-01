"""Optional plain-English advisor.

The advisor never actuates the suit. It may explain a frame and a command
in ordinary language. A language-model suggestion cannot override the
safety core or emergency mode.

Offline mode needs no API key: it renders a deterministic briefing from the
cited thresholds and the current command. An OpenAI-compatible endpoint, or
the optional ``onepass`` package, can be used when the user asks for it.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Optional

from ..frames import Command, SensorFrame
from ..knowledge.retrieve import retrieve
from ..units import kpa_to_psi


def brief(frame: SensorFrame, command: Command) -> str:
    """Deterministic offline briefing. No network, no secrets."""
    bits = [
        "Simulation only — not for real life support.",
        f"Source: {frame.source_kind.value} ({frame.source_name}) at t={frame.time_s:.0f}s.",
        f"Operator source: {command.source}; alert level: {command.alert_level.value}.",
    ]
    if frame.source_kind.value != "suit_sim" and frame.source_kind.value != "user_log":
        bits.append(f"This log is {frame.source_kind.value}, not spacesuit telemetry.")
    if frame.suit_pressure_kpa is not None:
        bits.append(
            f"Suit pressure {frame.suit_pressure_kpa:.2f} kPa "
            f"({kpa_to_psi(frame.suit_pressure_kpa):.2f} psi)."
        )
    if frame.ppco2_mmhg is not None:
        bits.append(f"ppCO2 {frame.ppco2_mmhg:.2f} mmHg (NASA cited maximum is 3 mmHg).")
    if frame.env_pressure_kpa is not None:
        bits.append(f"Environment pressure {frame.env_pressure_kpa:.3f} kPa (ambient, not suit).")
    if command.alerts:
        bits.append("Alerts: " + "; ".join(command.alerts))
    if command.return_guidance:
        bits.append(command.return_guidance)
    if command.beacon_message:
        bits.append(command.beacon_message)
    if not command.alerts:
        bits.append("No safety or emergency alerts on this tick.")
    return " ".join(bits)


def advise(
    frame: SensorFrame,
    command: Command,
    *,
    use_llm: bool = False,
    endpoint: Optional[str] = None,
    model: Optional[str] = None,
    question: Optional[str] = None,
) -> str:
    """Return a briefing. The LLM path is optional and cannot change ``command``."""
    offline = brief(frame, command)
    if question:
        hits = retrieve(question, limit=3)
        if hits:
            offline += " Cited notes: " + " | ".join(f"{h.title} ({h.source_url})" for h in hits)
    if not use_llm:
        return offline
    try:
        llm_text = _llm_explain(offline, endpoint=endpoint, model=model)
    except Exception as exc:  # noqa: BLE001 — advisor must never break the operator
        return offline + f" (LLM advisor unavailable: {exc})"
    if not llm_text:
        return offline
    return llm_text.strip() + "\n\n(Offline briefing kept for the record: " + offline + ")"


def _llm_explain(briefing: str, *, endpoint: Optional[str], model: Optional[str]) -> str:
    # Prefer onepass if installed and no explicit endpoint was given.
    if endpoint is None:
        text = _try_onepass(briefing)
        if text is not None:
            return text
        endpoint = os.environ.get("MSO_LLM_ENDPOINT") or os.environ.get("OPENAI_BASE_URL")
    if not endpoint:
        raise RuntimeError("no OpenAI-compatible endpoint configured")
    api_key = os.environ.get("MSO_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
    url = endpoint.rstrip("/")
    if not url.endswith("/chat/completions"):
        if url.endswith("/v1"):
            url = url + "/chat/completions"
        else:
            url = url + "/v1/chat/completions"
    payload: dict[str, Any] = {
        "model": model or os.environ.get("MSO_LLM_MODEL") or "gpt-4o-mini",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You explain a simulated Mars EVA-suit operator. "
                    "You must not invent sensor values or NASA figures. "
                    "You must say this is a simulation, not real life support. "
                    "You cannot change actuator commands."
                ),
            },
            {"role": "user", "content": briefing},
        ],
        "max_tokens": 400,
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
        body = json.loads(resp.read().decode("utf-8"))
    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError("empty LLM response")
    return str(choices[0].get("message", {}).get("content") or "")


def _try_onepass(briefing: str) -> Optional[str]:
    try:
        from onepass import complete  # type: ignore
        from onepass.providers import OpenAICompatProvider  # type: ignore
    except ImportError:
        return None
    endpoint = os.environ.get("MSO_LLM_ENDPOINT") or os.environ.get("OPENAI_BASE_URL")
    if not endpoint:
        return None
    provider = OpenAICompatProvider(
        api_base=endpoint,
        api_key=os.environ.get("MSO_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or "",
        model=os.environ.get("MSO_LLM_MODEL") or "gpt-4o-mini",
    )
    result = complete(
        "Explain this simulated Mars EVA-suit status. Do not invent numbers. "
        "Say it is a simulation, not real life support.\n\n" + briefing,
        provider=provider,
    )
    return result.text
