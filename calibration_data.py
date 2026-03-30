"""
CAMEPI Calibration Data
=========================
Empirical reference data for model calibration, sourced from:
  - World Bank World Development Indicators (WDI), 2023
  - UNAIDS Global AIDS Update, 2023
  - Spectrum/MINSANTE Cameroon (PSN 2023)
  - USAID/PEPFAR Cameroon contracts database

Author  : Nkemngu Blake
Project : CAMEPI
Date    : 2026-03-29

This module is imported by camepi_model.py to provide calibration targets
and demographic inputs grounded in real Cameroon data.
"""

# --------------------------------------------------
# HIV PREVALENCE TIME SERIES  (adults 15-49, %)
# Source: World Bank WDI 2023 (SP.DYN.AIDS.ZS)
# --------------------------------------------------
WDI_HIV_PREVALENCE = {
    1990: 0.8,
    1991: 1.1,
    1992: 1.4,
    1993: 1.8,
    1994: 2.3,
    1995: 2.8,
    1996: 3.4,
    1997: 3.8,
    1998: 4.3,
    1999: 4.6,
    2000: 4.8,
    2001: 5.0,
    2002: 5.0,
    2003: 5.0,
    2004: 4.9,
    2005: 4.8,
    2006: 4.7,
    2007: 4.6,
    2008: 4.5,
    2009: 4.4,
    2010: 4.3,
    2011: 4.1,
    2012: 4.0,
    2013: 3.9,
    2014: 3.7,
    2015: 3.6,
    2016: 3.4,
    2017: 3.3,
    2018: 3.2,
    2019: 3.0,
    2020: 2.9,
    2021: 2.8,
    2022: 2.6,
}

# UNAIDS estimates differ slightly from WDI (Spectrum-based modelling).
# Both sources are used to define the acceptable calibration range.
UNAIDS_CALIBRATION_TARGETS = {
    # (year): (point estimate, lower bound, upper bound)
    # Sources: UNAIDS 2023, Spectrum Cameroon 2023
    1990: (1.0,  0.7,  1.4),
    1995: (3.3,  2.4,  4.6),
    2001: (5.6,  4.0,  7.5),   # approximate epidemic peak
    2010: (4.8,  3.5,  6.5),
    2018: (3.4,  2.5,  4.6),
    2022: (2.8,  2.0,  3.8),
}

# Key calibration checkpoints used in model validation
# Format: (year, target %, tolerance_fraction)
# e.g. 0.30 = +/-30% from target is acceptable
CALIBRATION_CHECKPOINTS = [
    (1990, 1.0,  0.40),   # UNAIDS 1990; wide tolerance (early epidemic uncertainty)
    (1995, 3.3,  0.35),   # Spectrum 1995
    (2001, 5.6,  0.30),   # Approximate peak; WDI shows 5.0%, UNAIDS 5.6%
    (2010, 4.8,  0.30),   # Post-peak plateau; WDI shows 4.3%
    (2018, 3.4,  0.25),   # EDS Cameroon 2018
    (2022, 2.8,  0.25),   # PSN/MINSANTE 2023; WDI shows 2.6%
]

# --------------------------------------------------
# POPULATION DATA
# Source: World Bank WDI 2023 (SP.POP.TOTL)
# --------------------------------------------------
WDI_POPULATION_TOTAL = {
    1985:  9_761_730,
    1990: 11_331_821,
    1995: 13_058_516,
    2000: 14_912_631,
    2005: 17_074_594,
    2010: 19_668_066,
    2015: 22_763_414,
    2020: 26_210_558,
    2022: 27_632_771,
}

# Implied annual population growth rates (for demographic calibration)
# Derived from WDI population totals
WDI_POP_GROWTH_RATE = {
    1985: 0.028,
    1990: 0.029,
    1995: 0.028,
    2000: 0.027,
    2005: 0.028,
    2010: 0.027,
    2015: 0.026,
    2020: 0.025,
}

# --------------------------------------------------
# FERTILITY RATES
# Source: World Bank WDI (SP.DYN.TFRT.IN)
# --------------------------------------------------
WDI_FERTILITY_RATE = {
    1985: 6.58,
    1990: 6.39,
    1995: 5.96,
    2000: 5.53,
    2005: 5.41,
    2010: 5.16,
    2015: 4.83,
    2020: 4.54,
    2022: 4.38,
}

# Approximate crude birth rates from WDI fertility + age structure
# Derived from WDI fertility rate / 5 (women 15-49 as fraction) x population fraction
WDI_BIRTH_RATE = {
    1985: 0.046,
    1990: 0.044,
    1995: 0.042,
    2000: 0.040,
    2005: 0.038,
    2010: 0.037,
    2015: 0.036,
    2020: 0.034,
    2022: 0.033,
}

# --------------------------------------------------
# LIFE EXPECTANCY
# Source: World Bank WDI (SP.DYN.LE00.IN)
# --------------------------------------------------
WDI_LIFE_EXPECTANCY = {
    1985: 53.9,
    1990: 54.9,
    1995: 53.2,   # note dip during peak HIV period
    2000: 52.9,
    2005: 54.4,
    2010: 56.6,
    2015: 59.7,
    2020: 60.8,
    2022: 61.0,
}

# Derived background mortality (≈ 1/LE, smoothed for model use)
WDI_BACKGROUND_MORTALITY = {yr: round(1.0 / le / 50, 5)   # heuristic; see AGE_MU_BACK
                             for yr, le in WDI_LIFE_EXPECTANCY.items()}

# --------------------------------------------------
# TREATMENT CASCADE TARGETS (2022)
# Source: PSN/MINSANTE 2023, Spectrum Cameroon
# --------------------------------------------------
CASCADE_TARGETS_2022 = {
    "diagnosed_of_plhiv":    0.852,   # 1st 95 target: 85.2% diagnosed
    "art_of_diagnosed":      0.910,   # 2nd 95 target: 91.0% on ART of those diagnosed
    "suppressed_of_art":     0.803,   # 3rd 95 target: 80.3% virally suppressed on ART
    "art_of_plhiv":          0.775,   # overall ART coverage of all PLHIV: 77.5%
    "suppressed_of_plhiv":   0.658,   # overall viral suppression: 65.8%
    "plhiv_total_est":       490_000, # Spectrum 2023 estimate of PLHIV in Cameroon
}

# --------------------------------------------------
# USAID / PEPFAR FUNDING TIMELINE  (Cameroon)
# Source: USASpending.gov, USAID Cameroon contracts database
# Note: These represent USAID contract obligations, not total PEPFAR envelope.
# PEPFAR annual allocations to Cameroon are typically $60-90M (2010-2025).
# --------------------------------------------------
USAID_CONTRACTS_BY_YEAR = {
    1979:    962_000,
    1990:     75_000,
    1991:    170_000,
    1992:    733_000,
    1993:    317_000,
    2024:  1_275_000,
}

# PEPFAR approximate annual obligations to Cameroon (USD millions)
# Sources: PEPFAR Country Operational Plans / Congressional Budget Justifications
PEPFAR_ANNUAL_ESTIMATE_USD_M = {
    2004: 10.0,
    2005: 18.0,
    2006: 30.0,
    2007: 45.0,
    2008: 56.0,
    2009: 60.0,
    2010: 63.0,
    2011: 66.0,
    2012: 68.0,
    2013: 72.0,
    2014: 72.0,
    2015: 75.0,
    2016: 77.0,
    2017: 80.0,
    2018: 83.0,
    2019: 82.0,
    2020: 84.0,
    2021: 85.0,
    2022: 86.0,
    2023: 87.0,
    2024: 87.0,
    # 2025 freeze scenario: 15% cut proposed -> ~$74M
    # Worst case cut: 40% -> ~$52M
}

# --------------------------------------------------
# KEY POPULATION HIV PREVALENCE
# Source: IBBS Cameroon 2016/2017
# --------------------------------------------------
KP_HIV_PREVALENCE = {
    "FSW_national_2017":     0.243,   # Female Sex Workers, national
    "FSW_national_2009":     0.365,   # FSW, earlier survey (declining trend)
    "MSM_national_2016":     0.207,   # Men who have Sex with Men, national
    "MSM_Yaounde_2016":      0.451,   # MSM in Yaoundé (drives national dynamics)
    "MSM_Douala_2016":       0.257,   # MSM in Douala
    "PWID_national":         0.030,   # People Who Inject Drugs (estimated)
}

# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------
def get_wdi_prevalence_series():
    """Return sorted list of (year, prevalence%) from WDI."""
    return sorted(WDI_HIV_PREVALENCE.items())


def get_calibration_targets():
    """Return list of (year, target_pct, tolerance_frac) for calibration report."""
    return CALIBRATION_CHECKPOINTS


def wdi_prevalence_at(year, source="unaids"):
    """Return HIV prevalence (%) at a given year.
    source: 'wdi' (World Bank WDI) or 'unaids' (UNAIDS point estimate)
    """
    if source == "wdi":
        return WDI_HIV_PREVALENCE.get(year, float("nan"))
    else:
        tgt = UNAIDS_CALIBRATION_TARGETS.get(year)
        return tgt[0] if tgt else float("nan")


if __name__ == "__main__":
    print("CAMEPI Calibration Data Summary")
    print("=" * 45)
    print("\nWDI HIV Prevalence (Cameroon, 15-49):")
    for yr, v in get_wdi_prevalence_series():
        bar = "#" * int(v * 3)
        print(f"  {yr}: {v:4.1f}%  {bar}")
    print("\nCalibration checkpoints:")
    print(f"  {'Year':>5}  {'Target%':>8}  {'Tolerance':>10}  {'WDI%':>8}")
    for yr, tgt, tol in get_calibration_targets():
        wdi = WDI_HIV_PREVALENCE.get(yr, float("nan"))
        print(f"  {yr:>5}  {tgt:>8.1f}  {tol*100:>9.0f}%  {wdi:>8.1f}")
    print("\nPEPFAR funding (approximate, USD millions):")
    for yr, v in sorted(PEPFAR_ANNUAL_ESTIMATE_USD_M.items()):
        if yr >= 2010:
            print(f"  {yr}: ${v:.0f}M")
