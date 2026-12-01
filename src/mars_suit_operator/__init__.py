"""Mars suit operator: a simulation of an AI EVA-suit operator.

This package is a desktop simulation and research toolkit. It is not a flight
system, not a medical device, and must never be used to operate or advise real
life-support equipment.
"""

from .frames import Command, SensorFrame, SourceKind

__all__ = ["Command", "SensorFrame", "SourceKind", "__version__"]

__version__ = "0.1.0"
