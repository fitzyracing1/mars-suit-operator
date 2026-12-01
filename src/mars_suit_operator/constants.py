"""Cited setpoints and clearly labeled modeling assumptions.

Every number that is presented as a NASA (or other public) figure names its
source. Numbers used only to make the desktop simulation run are in the
``Assumption`` section and must not be quoted as official suit specifications.
"""

from __future__ import annotations

from .units import (
    KG_PER_LBM,
    btu_per_hr_to_w,
    mbar_to_kpa,
    mmhg_to_kpa,
    psi_to_kpa,
)

# ---------------------------------------------------------------------------
# Mars environment (public fact sheets)
# ---------------------------------------------------------------------------

# NASA NSSDC Mars Fact Sheet, last updated 19 May 2025, retrieved 2026-11-30:
# https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html
# "Surface pressure: 6.36 mb at mean radius (variable from 4.0 to 8.7 mb
# depending on season) [6.9 mb to 9 mb (Viking 1 Lander site)]"
MARS_SURFACE_PRESSURE_MEAN_MBAR = 6.36
MARS_SURFACE_PRESSURE_SEASONAL_MBAR = (4.0, 8.7)
VIKING_1_PRESSURE_MBAR = (6.9, 9.0)
MARS_SURFACE_PRESSURE_MEAN_KPA = mbar_to_kpa(MARS_SURFACE_PRESSURE_MEAN_MBAR)

# Same fact sheet:
# "Average temperature: ~214 K (-59 C)"
# "Diurnal temperature range: 184 K to 242 K (-89 to -31 C) (Viking 1 Lander site)"
# "Surface gravity (mean) (m/s^2) 3.73"
# "Solar irradiance (W/m^2) 586.2"
# "Atmospheric composition (by volume): Major: Carbon Dioxide (CO2) - 95.1%;
#  Nitrogen (N2) - 2.59%; Argon (Ar) - 1.94%; Oxygen (O2) - 0.16%;
#  Carbon Monoxide (CO) - 0.06%"
MARS_AVG_TEMP_K = 214.0
VIKING_1_DIURNAL_TEMP_K = (184.0, 242.0)
MARS_GRAVITY_M_S2 = 3.73
MARS_SOLAR_IRRADIANCE_W_M2 = 586.2
MARS_ATMOS_COMPOSITION = {
    "CO2": 0.951,
    "N2": 0.0259,
    "Ar": 0.0194,
    "O2": 0.0016,
    "CO": 0.0006,
}

# NASA Science, "Mars Facts", retrieved 2026-11-30:
# https://science.nasa.gov/mars/facts/
# "The temperature on Mars can be as high as 70 degrees Fahrenheit
# (20 degrees Celsius) or as low as about -225 degrees Fahrenheit
# (-153 degrees Celsius)."
# Equator at noon: "spring at your feet (75 degrees Fahrenheit or 24 degrees
# Celsius) and winter at your head (32 degrees Fahrenheit or 0 degrees Celsius)."
NASA_MARS_FACTS_TEMP_C = (-153.0, 20.0)
NASA_MARS_FACTS_EQUATOR_NOON_C = (0.0, 24.0)

# NASA presentation, Lisa C. Simonsen, "The Martian Radiation Environment
# and Human Health Risks," NTRS 20240009831, 6 August 2024:
# https://ntrs.nasa.gov/citations/20240009831
# Mars Surface: "Dose eq. rate similar to ISS (~0.65 mSv/day)"
# The same charts report MSL RAD measurements at Gale Floor of
# "0.64 mSv/day*" annotated "*Hassler et al. 2014".
MARS_SURFACE_DOSE_EQ_MSV_DAY_APPROX = 0.65
MSL_RAD_GALE_DOSE_EQ_MSV_DAY = 0.64

# Archer et al., "Perchlorate on Mars – Overview and Implications,"
# NTRS 20190028297:
# https://ntrs.nasa.gov/citations/20190028297
# "Perchlorate was first detected on Mars by the Wet Chemistry Laboratory
# (WCL) instrument on the Phoenix lander at a concentration of ~0.5 wt%
# in northern plains soils."
PHOENIX_PERCHLORATE_WT_PCT = 0.5

# ---------------------------------------------------------------------------
# Suit / PLSS setpoints (public NASA technical papers)
# ---------------------------------------------------------------------------

# Ogilvie and Campbell, "Space Suit Portable Life Support System Oxygen
# Regulator," ICES 2023, NTRS 20230007781:
# https://ntrs.nasa.gov/citations/20230007781
# "The regulators are designed to operate in vacuum and provide pressure at
# 4.3 psia for nominal EVA operations. This lower pressure is made possible
# by providing 100% O2"
# Table 2. Regulator Setpoints includes:
#   3.6  SOR – nested backup pressure (EVA)
#   4.3  POR - Nominal EVA pressure (EVA)
#   8.2  POR – Reduced prebreathe and DCS treatment
# and "Set the SOR to ON ... 3.6 +/- 0.1 psid."
# "Set the POR to 0.9 psid to start the pressure decay leakage check"
SUIT_NOMINAL_EVA_PSIA = 4.3
SUIT_SOR_BACKUP_PSID = 3.6
SUIT_SOR_BACKUP_TOLERANCE_PSID = 0.1
SUIT_DCS_PSID = 8.2
SUIT_LEAK_CHECK_PSID = 0.9
SUIT_O2_MOLE_FRACTION = 1.0
SUIT_NOMINAL_EVA_KPA = psi_to_kpa(SUIT_NOMINAL_EVA_PSIA)
SUIT_SOR_BACKUP_KPA = psi_to_kpa(SUIT_SOR_BACKUP_PSID)

# Barnes, "Exploration Extravehicular Mobility Unit 11 Foot Vacuum" (ICES 2025),
# NTRS 20250003966:
# https://ntrs.nasa.gov/citations/20250003966
# "ensures that the CO2 scrubber maintains partial pressure levels below
# NASA's requirement of max 3 mmHg CO2."
PPCO2_MAX_MMHG = 3.0
PPCO2_MAX_KPA = mmhg_to_kpa(PPCO2_MAX_MMHG)

# Barnes, Cox, Wichman, and Campbell, "Advanced EMU Portable Life Support
# System (PLSS) and Shuttle/ISS EMU Schematics, a Comparison," NTRS 20120009158:
# https://ntrs.nasa.gov/citations/20120009158
# "AEMU duration: 8hrs @ 1200 BTU/hr"
# "Shuttle/ISS EMU Duration: 7hrs @ 1000 BTU/hr"
# "The POV stores ~1.8 lbs of usable oxygen ... nominal charge pressure of
# 3000 psia"
# "The SOV stores ~1.8 lbs of usable oxygen"
# Fan "flowrates variable between 3-8 acfm with nominal set-points between
# 4.5-6 acfm"
# Open-loop purge "at 2 pph and 3.4 pph sourced from 1.8 lbs O2 stored at
# ~3000 psia"
# Mini-ME "sized to allow up to 300 BTU of heat storage"
AEMU_DURATION_HR = 8.0
AEMU_METABOLIC_BTU_HR = 1200.0
SHUTTLE_EMU_DURATION_HR = 7.0
SHUTTLE_EMU_METABOLIC_BTU_HR = 1000.0
O2_USABLE_LBM_PER_TANK = 1.8
O2_USABLE_KG_PER_TANK = O2_USABLE_LBM_PER_TANK * KG_PER_LBM
O2_CHARGE_PSIA = 3000.0
VENT_MIN_ACFM = 3.0
VENT_MAX_ACFM = 8.0
VENT_NOMINAL_ACFM = (4.5, 6.0)
PURGE_FLOW_PPH = (2.0, 3.4)
HEAT_STORAGE_ALLOWABLE_BTU = 300.0
AEMU_METABOLIC_W = btu_per_hr_to_w(AEMU_METABOLIC_BTU_HR)
SHUTTLE_EMU_METABOLIC_W = btu_per_hr_to_w(SHUTTLE_EMU_METABOLIC_BTU_HR)

# Nyberg, "Design and Development of a Regenerative Blower for EVA Suit
# Ventilation," NTRS 20110008716:
# baseline helmet flow 4.7 actual ft^3/min at 4.3 psia, max power 8.0 W.
VENT_BASELINE_ACFM = 4.7
FAN_MAX_W = 8.0

# Iovine, "Space Suit Thermal Dynamics," NTRS 20000081742:
# Shuttle EMU designed for: 7 hours maximum; average metabolic rate of
# 1000 Btu/hr (293 W) for 7 hours; peak 1600 Btu/hr (469 W) for 15 minutes;
# minimum 400 Btu/hr.
# "The WCL typically picks up 60-80% of the astronaut's metabolic heat load"
# "The VL typically picks up 20-40%"
SHUTTLE_PEAK_METABOLIC_BTU_HR = 1600.0
SHUTTLE_MIN_METABOLIC_BTU_HR = 400.0
SHUTTLE_PEAK_DURATION_MIN = 15.0
VENT_HEAT_SHARE_RANGE = (0.20, 0.40)
LOOP_HEAT_SHARE_RANGE = (0.60, 0.80)
SHUTTLE_PEAK_METABOLIC_W = btu_per_hr_to_w(SHUTTLE_PEAK_METABOLIC_BTU_HR)
SHUTTLE_MIN_METABOLIC_W = btu_per_hr_to_w(SHUTTLE_MIN_METABOLIC_BTU_HR)

# xEMU thermal-vacuum overview, NTRS 20240000686:
# "internal suit pressures around 4.3 psia (29.6 kPa) nominally."
XEMU_NOMINAL_KPA_REPORTED = 29.6

# ---------------------------------------------------------------------------
# Toolkit policy thresholds (NOT official NASA abort limits)
# ---------------------------------------------------------------------------
# These decide when the simulated operator raises a caution or declares an
# emergency. They sit next to cited setpoints (for example, a caution just
# above the 3.6 psid SOR backup, or a CO2 caution below the 3 mmHg maximum)
# so the desktop demo has a margin, but they are this toolkit's policy.

PRESSURE_CAUTION_PSIA = 4.1  # bottom of the AEMU "4.1-8.4 psid" nominal range
PRESSURE_CAUTION_KPA = psi_to_kpa(PRESSURE_CAUTION_PSIA)
PPCO2_CAUTION_MMHG = 2.0
RAPID_PRESSURE_DROP_KPA_PER_S = 0.05  # ~0.44 psi/min; toolkit policy
LEAK_EMERGENCY_KPA_PER_MIN = 1.0  # toolkit policy
O2_RETURN_MARGIN_S = 30.0 * 60.0  # inspired by Shuttle 30-min reserve mentions
BATTERY_RETURN_MARGIN_S = 30.0 * 60.0
CREW_INPUT_TIMEOUT_S = 90.0  # toolkit policy for "no input"
HEART_RATE_UNRESPONSIVE_BPM = 30.0  # proxy floor, not a medical criterion
HEAT_STORAGE_EMERGENCY_BTU = 250.0  # below the cited 300 BTU allowable
NOMINAL_FAN_ACFM = 5.0  # midpoint of the cited 4.5-6 acfm nominal band

# ---------------------------------------------------------------------------
# Modeling assumptions (not cited NASA hardware values)
# ---------------------------------------------------------------------------

# Time to walk back to a habitat or rover in the default scenarios, seconds.
DEFAULT_TIME_TO_HABITAT_S = 30.0 * 60.0

# Battery is modeled as an 8-hour energy budget at nominal loads. No public
# official xEMU flight-battery watt-hour figure is used here.
NOMINAL_BATTERY_DURATION_S = AEMU_DURATION_HR * 3600.0
NOMINAL_BATTERY_W = 40.0  # assumed avionics + pump + fan + comms load
BATTERY_CAPACITY_WH = NOMINAL_BATTERY_W * AEMU_DURATION_HR

# Primary usable O2 is modeled to last the cited 8 h at 1200 BTU/hr when there
# is no off-nominal leak. Leak mass is extra and shortens that time.
NOMINAL_O2_DURATION_S = AEMU_DURATION_HR * 3600.0
