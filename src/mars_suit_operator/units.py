"""Unit conversions used by the simulator.

Pressure and energy factors below are standard SI relationships, not suit
measurements. Suit setpoints themselves live in ``constants`` and each one
names its source.
"""

from __future__ import annotations

# 1 pound-force per square inch = 6894.757 Pa (international avoirdupois pound
# and the standard gravity definition of the pound-force).
PA_PER_PSI = 6894.757
KPA_PER_PSI = PA_PER_PSI / 1000.0

# 1 mmHg (torr) = 133.322 Pa (conventional millimetre of mercury).
PA_PER_MMHG = 133.322
MMHG_PER_KPA = 1000.0 / PA_PER_MMHG

# 1 British thermal unit (IT) = 1055.05585262 J.
J_PER_BTU = 1055.05585262
W_PER_BTU_PER_HR = J_PER_BTU / 3600.0

# 1 avoirdupois pound = 0.45359237 kg (exact, international yard and pound).
KG_PER_LBM = 0.45359237

# 1 millibar = 100 Pa = 0.1 kPa.
PA_PER_MBAR = 100.0
KPA_PER_MBAR = 0.1


def psi_to_kpa(psi: float) -> float:
    return psi * KPA_PER_PSI


def kpa_to_psi(kpa: float) -> float:
    return kpa / KPA_PER_PSI


def mmhg_to_kpa(mmhg: float) -> float:
    return (mmhg * PA_PER_MMHG) / 1000.0


def kpa_to_mmhg(kpa: float) -> float:
    return kpa * MMHG_PER_KPA


def btu_per_hr_to_w(btu_per_hr: float) -> float:
    return btu_per_hr * W_PER_BTU_PER_HR


def w_to_btu_per_hr(watts: float) -> float:
    return watts / W_PER_BTU_PER_HR


def lbm_to_kg(lbm: float) -> float:
    return lbm * KG_PER_LBM


def mbar_to_kpa(mbar: float) -> float:
    return mbar * KPA_PER_MBAR


def pa_to_kpa(pascals: float) -> float:
    return pascals / 1000.0


def k_to_c(kelvin: float) -> float:
    return kelvin - 273.15


def c_to_k(celsius: float) -> float:
    return celsius + 273.15
