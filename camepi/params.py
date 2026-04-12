"""
camepi/params.py — All configuration, constants, and region/risk/age data.

This module contains every tunable parameter and structural constant for
the CAMEPI compartmental model. No ODE logic lives here.
"""
import os
import numpy as np

# ---------------------------------------------------------------------------
# Master CONFIG dict — all tunable parameters
# ---------------------------------------------------------------------------
CONFIG = {
    # Simulation
    "start_year":    1985,
    "end_year":      2070,
    "dt":            0.1,
    "rng_seed":      2026,

    # Population
    "N_total":       1_000_000,

    # Transmission
    "base_beta":     0.0025,       # per-contact probability
    "mean_contacts": 4.12,
    "mixing_eps":    0.20,         # within-group preference (0=random, 1=full)
    "circ_efficacy": 0.60,

    # Infectivity multipliers (relative to chronic undiagnosed = 1.0)
    "mult_acute":    8.0,
    "mult_chronic":  1.0,
    "mult_diag":     0.50,
    "mult_art":      0.26,         # 80.3% suppressed
    "mult_aids":     3.0,

    # Disease progression
    "sigma_acute":   4.0,          # acute -> chronic  (1/0.25 yr)
    "sigma_chronic": 1 / 9.0,      # chronic -> AIDS    (9 yr mean)
    "sigma_diag":    1 / 18.0,     # diagnosed -> AIDS  (partial care)
    "mu_acute":      0.005,
    "mu_chronic":    0.010,
    "mu_diag":       0.008,
    "mu_art":        0.010,
    "mu_aids":       0.45,
    "art_ltfu":      0.08,         # loss-to-follow-up /yr

    # Female susceptibility
    "female_vulnerability": 1.50,

    # Monte Carlo (LHS)
    "mc_samples":    30,
    "mc_dt":         0.2,
    "mc_accept_tol": 0.30,

    # Epidemic phase multipliers (calibrated against WDI prevalence series)
    # effective beta = base_beta * multiplier
    "phase_schedule": [
        (1985, 1990, 1.32),   # emergence
        (1990, 2003, 2.70),   # rapid growth
        (2003, 2007, 1.50),   # behavioural transition + early PEPFAR
        (2007, 2015, 1.80),   # KP-driven + ART ramp
        (2015, 2070, 0.95),   # ART dominant
    ],

    # Uncertainty bands
    "uncertainty_bands": {
        "low":     {"beta_scale": 0.85, "sigma_c": 1/11, "ltfu": 0.05,
                    "tr_scale": 0.90, "f_vuln": 1.35},
        "central": {"beta_scale": 1.00, "sigma_c": 1/9,  "ltfu": 0.08,
                    "tr_scale": 1.00, "f_vuln": 1.50},
        "high":    {"beta_scale": 1.15, "sigma_c": 1/7,  "ltfu": 0.11,
                    "tr_scale": 1.10, "f_vuln": 1.65},
    },

    # Cost-effectiveness (2023 USD)
    "cost_art_per_yr":       300,
    "cost_test_per_event":     5,
    "cost_prep_oral_per_yr": 150,
    "cost_prep_lcv_per_yr":  200,
    "cost_discount_rate":    0.03,

    # Output
    "output_root":    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results"),
    "dpi":            150,
    "figure_format":  "png",
}

PEPFAR_SWEEP_LEVELS = [-0.50, -0.40, -0.30, -0.20, -0.10, 0.0, +0.10]

# ---------------------------------------------------------------------------
# Region data (12 epidemiological strata)
# ---------------------------------------------------------------------------
REGION_DATA = {
    #  name         pop_frac  hiv_1985   hiv_2022  circ   msm_f  fsw_f  conflict_start  art_dis  test_dis
    "Douala":     {"pop_frac":0.152,"hiv_1985":0.00540,"hiv_2022":0.024,"circ":0.12,"msm_f":0.022,"fsw_f":0.014,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "Yaoundé":    {"pop_frac":0.140,"hiv_1985":0.00490,"hiv_2022":0.024,"circ":0.10,"msm_f":0.045,"fsw_f":0.012,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "South":      {"pop_frac":0.030,"hiv_1985":0.00420,"hiv_2022":0.056,"circ":0.08,"msm_f":0.012,"fsw_f":0.011,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "East":       {"pop_frac":0.034,"hiv_1985":0.00400,"hiv_2022":0.054,"circ":0.09,"msm_f":0.011,"fsw_f":0.011,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "Centre":     {"pop_frac":0.072,"hiv_1985":0.00350,"hiv_2022":0.034,"circ":0.11,"msm_f":0.020,"fsw_f":0.011,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "South West": {"pop_frac":0.058,"hiv_1985":0.00320,"hiv_2022":0.032,"circ":0.08,"msm_f":0.012,"fsw_f":0.011,"conflict_start":2016, "art_dis":0.32,"test_dis":0.55},
    "Adamawa":    {"pop_frac":0.044,"hiv_1985":0.00260,"hiv_2022":0.040,"circ":0.75,"msm_f":0.010,"fsw_f":0.010,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "North West": {"pop_frac":0.079,"hiv_1985":0.00220,"hiv_2022":0.040,"circ":0.15,"msm_f":0.012,"fsw_f":0.011,"conflict_start":2016, "art_dis":0.38,"test_dis":0.60},
    "Littoral":   {"pop_frac":0.044,"hiv_1985":0.00200,"hiv_2022":0.013,"circ":0.12,"msm_f":0.013,"fsw_f":0.012,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "West":       {"pop_frac":0.082,"hiv_1985":0.00140,"hiv_2022":0.015,"circ":0.14,"msm_f":0.012,"fsw_f":0.010,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "North":      {"pop_frac":0.087,"hiv_1985":0.00110,"hiv_2022":0.016,"circ":0.82,"msm_f":0.009,"fsw_f":0.010,"conflict_start":None,"art_dis":0.00,"test_dis":0.00},
    "Far North":  {"pop_frac":0.152,"hiv_1985":0.00075,"hiv_2022":0.011,"circ":0.90,"msm_f":0.008,"fsw_f":0.009,"conflict_start":2014, "art_dis":0.28,"test_dis":0.45},
}
REGION_NAMES = list(REGION_DATA.keys())
N_REGIONS = len(REGION_NAMES)

# National 2022 prevalence (population-weighted)
NAT_PREV_2022 = sum(
    REGION_DATA[rn]["pop_frac"] * REGION_DATA[rn]["hiv_2022"] for rn in REGION_NAMES
)

# Per-region beta scalar so long-run prevalence tracks 2022 stratification
BETA_REGIONAL = {
    rn: (REGION_DATA[rn]["hiv_2022"] / NAT_PREV_2022) ** 0.45
    for rn in REGION_NAMES
}

# Circumcision protection by region
CIRC_PROT = [
    REGION_DATA[rn]["circ"] * CONFIG["circ_efficacy"] for rn in REGION_NAMES
]

# ---------------------------------------------------------------------------
# Risk groups
# ---------------------------------------------------------------------------
N_RISK = 3
RISK_NAMES      = ["Low", "Medium", "High/KP"]
RISK_PROPS      = np.array([0.85, 0.14, 0.01])
RISK_CMULT      = np.array([0.70, 1.60, 52.24])
RISK_INIT_MULTS = np.array([0.06, 1.20, 18.0])


def regional_risk_props(rd):
    """Region-specific risk-group fractions from IBBS survey data."""
    kp   = min(rd["msm_f"] + rd["fsw_f"], 0.06)
    kp2  = np.clip(kp / 0.022 * RISK_PROPS[2], 0.003, 0.08)
    rem  = 1.0 - kp2
    lo   = RISK_PROPS[0] / (RISK_PROPS[0] + RISK_PROPS[1]) * rem
    return np.array([lo, rem - lo, kp2])


def mixing_matrix(props, c_mults, eps=0.20):
    """Activity-proportionate assortative mixing matrix."""
    act_props = (props * c_mults) / (props * c_mults).sum()
    n = len(props)
    m = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            m[i, j] = (1.0 - eps) * act_props[j] + eps * float(i == j)
    return m


R_PROPS_ALL = np.array(
    [regional_risk_props(REGION_DATA[rn]) for rn in REGION_NAMES]
)
MIX_ALL = np.array(
    [mixing_matrix(R_PROPS_ALL[r], RISK_CMULT, CONFIG["mixing_eps"])
     for r in range(N_REGIONS)]
)

# ---------------------------------------------------------------------------
# Age group parameters (4 strata)
# ---------------------------------------------------------------------------
N_AGE = 4
AGE_NAMES       = ["0-14", "15-24", "25-49", "50+"]
AGE_PROPS_1985  = np.array([0.44, 0.20, 0.28, 0.08])
AGE_RATE        = np.array([1 / 14.0, 1 / 10.0, 1 / 25.0, 0.0])
AGE_MU_BACK     = np.array([0.008, 0.003, 0.007, 0.030])
AGE_ACT_MULT    = np.array([0.08, 1.35, 1.00, 0.40])
AGE_SIGMA_MULT  = np.array([0.85, 0.95, 1.00, 1.25])
AGE_MU_HIV_MULT = np.array([0.80, 0.85, 1.00, 1.40])
AGE_CASCADE_MULT = np.array([0.60, 0.85, 1.00, 0.75])
AGE_HIV_INIT_MULT = np.array([0.02, 1.60, 1.40, 0.50])

# ---------------------------------------------------------------------------
# Sex
# ---------------------------------------------------------------------------
N_SEX = 2
SEX_NAMES = ["Male", "Female"]

# ---------------------------------------------------------------------------
# Compartment indices
# ---------------------------------------------------------------------------
N_COMP = 7
S_, A_, C_, D_, T_, W_, CN_ = 0, 1, 2, 3, 4, 5, 6
COMP_NAMES = ["S", "A", "C", "D", "T", "W", "CN"]

# Total state vector dimension
STATE_DIM = N_REGIONS * N_RISK * N_SEX * N_AGE * N_COMP  # = 2016

# ---------------------------------------------------------------------------
# Demographic rates (time-varying, Cameroon 1985-2023)
# Sources: UN WPP 2022, World Bank WDI
# ---------------------------------------------------------------------------
_DEMO_YRS = np.array([1985, 1990, 1995, 2000, 2005, 2010, 2015, 2020, 2023], dtype=float)
_BIRTH_R  = np.array([0.047, 0.043, 0.042, 0.040, 0.038, 0.037, 0.036, 0.034, 0.033])
_DEATH_R  = np.array([0.016, 0.015, 0.015, 0.015, 0.015, 0.014, 0.014, 0.014, 0.014])


def birth_rate(year):
    """Return interpolated crude birth rate for a given year."""
    return float(np.interp(year, _DEMO_YRS, _BIRTH_R))


def death_rate(year):
    """Return interpolated crude death rate (background) for a given year."""
    return float(np.interp(year, _DEMO_YRS, _DEATH_R))


# ---------------------------------------------------------------------------
# Historical cascade rates (time-series interpolated)
# Calibrated from PSN/MINSANTE and EDS data
# ---------------------------------------------------------------------------
_TR_YRS = np.array([1985, 2000, 2005, 2010, 2015, 2020, 2022], dtype=float)
_TR_VAL = np.array([0.01, 0.03, 0.10, 0.25, 0.42, 0.55, 0.64])   # test rate /yr

_AI_YRS = np.array([1985, 2002, 2005, 2010, 2015, 2020, 2022], dtype=float)
_AI_VAL = np.array([0.00, 0.10, 0.25, 0.55, 0.80, 1.00, 1.05])   # ART init rate /yr


def test_rate_hist(year):
    """Return historical HIV testing rate for a given year."""
    return float(np.interp(year, _TR_YRS, _TR_VAL, left=0.01, right=0.64))


def art_init_hist(year):
    """Return historical ART initiation rate for a given year."""
    return float(np.interp(year, _AI_YRS, _AI_VAL, left=0.00, right=1.05))


# ---------------------------------------------------------------------------
# Epidemic phase multiplier
# ---------------------------------------------------------------------------
def phase_mult(year, config=None):
    """Return the epidemic-phase transmission multiplier for a given year."""
    cfg = config if config is not None else CONFIG
    for y0, y1, m in cfg["phase_schedule"]:
        if y0 <= year < y1:
            return m
    return cfg["phase_schedule"][-1][2]
