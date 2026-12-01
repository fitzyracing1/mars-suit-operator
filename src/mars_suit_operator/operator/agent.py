"""The operator loop: sense, decide, log.

Decision order, on every tick:

1. Read the sensor frame (simulator or log). Missing fields stay missing.
2. If a latching off switch is killed, the AI does not actuate.
3. The emergency core and the safety core both evaluate the frame.
4. The optional language-model advisor may explain, but cannot actuate.
5. A latched human override always wins over the AI.
6. Otherwise emergency commands win over the safety core's routine commands.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from ..constants import DEFAULT_TIME_TO_HABITAT_S
from ..frames import Command, SensorFrame
from .advisor import advise
from .emergency import EmergencyCore
from .eventlog import EventLog
from .override import ManualOverride, offswitch_killed
from .safety import SafetyCore


@dataclass
class TickResult:
    frame: SensorFrame
    command: Command
    briefing: str
    ai_blocked: bool = False
    override_latched: bool = False
    emergency: bool = False


@dataclass
class Operator:
    time_to_habitat_s: float = DEFAULT_TIME_TO_HABITAT_S
    log: EventLog = field(default_factory=EventLog)
    safety: SafetyCore = field(default_factory=SafetyCore)
    emergency: EmergencyCore = field(init=False)
    override: ManualOverride = field(default_factory=ManualOverride)
    offswitch: Any = None
    use_llm: bool = False
    llm_endpoint: Optional[str] = None

    def __post_init__(self) -> None:
        self.emergency = EmergencyCore(log=self.log)

    def tick(self, frame: SensorFrame, question: Optional[str] = None) -> TickResult:
        safety_cmd = self.safety.evaluate(frame, self.time_to_habitat_s)
        _state, emergency_cmd = self.emergency.evaluate(frame, self.time_to_habitat_s)

        killed = offswitch_killed(self.offswitch)
        if killed:
            self.log.record(
                frame.time_s,
                "offswitch",
                "off switch is killed; AI actuation is frozen",
            )

        ai_cmd = emergency_cmd if emergency_cmd is not None else safety_cmd
        if emergency_cmd is not None and safety_cmd.alerts:
            # Keep routine safety alerts in the log next to emergency actions.
            ai_cmd = ai_cmd.with_alerts(*safety_cmd.alerts)

        ai_blocked = False
        if self.override.latched and self.override.command is not None:
            command = self._human_wins(self.override.command, ai_cmd)
            ai_blocked = True
            self.log.record(
                frame.time_s,
                "override",
                "human override is latched; wearer command wins",
                reason=self.override.reason,
            )
        elif killed:
            command = Command(source="offswitch", alerts=("AI actuation frozen by off switch",))
            ai_blocked = True
        else:
            command = ai_cmd

        briefing = advise(
            frame,
            command,
            use_llm=self.use_llm,
            endpoint=self.llm_endpoint,
            question=question,
        )
        self.log.record(
            frame.time_s,
            "tick",
            f"alert={command.alert_level.value} source={command.source}",
            alerts=list(command.alerts),
            recommend_return=command.recommend_return,
            emergency=emergency_cmd is not None,
        )
        return TickResult(
            frame=frame,
            command=command,
            briefing=briefing,
            ai_blocked=ai_blocked,
            override_latched=self.override.latched,
            emergency=emergency_cmd is not None,
        )

    def _human_wins(self, human: Command, ai: Command) -> Command:
        """Wearer actuators win; AI alerts and guidance stay visible in the log."""
        merged = Command(
            o2_flow_frac=human.o2_flow_frac,
            fan_acfm=human.fan_acfm,
            coolant_flow_frac=human.coolant_flow_frac,
            power_mode=human.power_mode,
            use_secondary_o2=human.use_secondary_o2,
            purge_open=human.purge_open,
            isolate_leak=human.isolate_leak,
            recommend_return=human.recommend_return,
            recommend_abort=human.recommend_abort,
            send_distress=human.send_distress,
            alert_level=ai.alert_level,
            alerts=tuple(
                list(human.alerts)
                + ["human override latched"]
                + [a for a in ai.alerts if a not in human.alerts]
            ),
            source="human",
            consumables_countdown_s=ai.consumables_countdown_s,
            return_guidance=ai.return_guidance,
            beacon_message=ai.beacon_message,
        )
        return merged
