from mars_suit_operator.constants import (
    MARS_SURFACE_PRESSURE_MEAN_KPA,
    SUIT_NOMINAL_EVA_KPA,
    XEMU_NOMINAL_KPA_REPORTED,
)
from mars_suit_operator.units import kpa_to_psi, mbar_to_kpa, psi_to_kpa


def test_4_3_psia_is_about_29_6_kpa():
    assert abs(psi_to_kpa(4.3) - 29.6) < 0.05
    assert abs(SUIT_NOMINAL_EVA_KPA - XEMU_NOMINAL_KPA_REPORTED) < 0.05
    assert abs(kpa_to_psi(SUIT_NOMINAL_EVA_KPA) - 4.3) < 1e-9


def test_636_kpa_from_nssdc_mean_mbar():
    assert abs(mbar_to_kpa(6.36) - 0.636) < 1e-12
    assert abs(MARS_SURFACE_PRESSURE_MEAN_KPA - 0.636) < 1e-12
