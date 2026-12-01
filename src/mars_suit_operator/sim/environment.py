"""Mars surface boundary conditions for the suit simulator."""

from __future__ import annotations

from dataclasses import dataclass

from ..constants import MARS_AVG_TEMP_K, MARS_SURFACE_PRESSURE_MEAN_KPA
from ..units import k_to_c


@dataclass
class MarsEnvironment:
    """Ambient conditions around the simulated suit.

    Defaults are the NSSDC mean surface pressure (6.36 mbar) and average
    temperature (~214 K). Callers may replace them with rover-log values;
    those values are still environment data, not suit telemetry.
    """

    pressure_kpa: float = MARS_SURFACE_PRESSURE_MEAN_KPA
    temp_c: float = k_to_c(MARS_AVG_TEMP_K)
    dust_opacity: str = "clear"
    dust_load_frac: float = 0.0
