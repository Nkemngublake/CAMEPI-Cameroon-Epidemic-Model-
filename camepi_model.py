"""
CAMEPI -- Cameroon Epidemic Projection Model

Deterministic ODE compartmental model of the HIV epidemic in Cameroon,
1985-2070, under three policy scenarios.

State vector : 12 regions x 3 risk groups x 2 sexes x 4 age groups x 7 compartments = 2016 vars
Compartments : S (Susceptible), A (Acute), C (Chronic undiagnosed), D (Diagnosed),
               T (On ART), W (AIDS untreated), CN (cumulative new infections)

Calibration targets (UNAIDS / WDI / PSN):
    1990: 1.0%   2001: 5.6%   2010: 4.8%   2022: 2.8%

Author  : Nkemngu Blake
Date    : March 2026
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import json, os, sys, time, warnings
from datetime import datetime

warnings.filterwarnings("ignore")

# Ensure calibration module on import path
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
try:
    from calibration_data import (
        CALIBRATION_CHECKPOINTS as _CAL_CHECKPOINTS,
        WDI_HIV_PREVALENCE       as _WDI_HIV,
        WDI_BIRTH_RATE           as _WDI_BIRTH_RATE,
        CASCADE_TARGETS_2022     as _CASCADE_TARGETS,
    )
    _CAL_DATA_LOADED = True
except ImportError:
    _CAL_DATA_LOADED = False
    _CAL_CHECKPOINTS = [(1990,1.0,0.40),(2001,5.6,0.30),(2010,4.8,0.30),(2022,2.8,0.25)]
    _WDI_HIV = {}
    _WDI_BIRTH_RATE = {}
    _CASCADE_TARGETS = {}

# ---------------------------------------------------------------------------
# Configuration -- all tunable parameters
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
    "output_root":    os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"),
    "dpi":            150,
    "figure_format":  "png",
}

PEPFAR_SWEEP_LEVELS = [-0.50, -0.40, -0.30, -0.20, -0.10, 0.0, +0.10]

# ---------------------------------------------------------------------------
# Region data (12 epidemiological strata)
# Sources, IBBS 2016/2017, UNAIDS/WDI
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

_NAT_PREV_2022 = sum(
    REGION_DATA[rn]["pop_frac"] * REGION_DATA[rn]["hiv_2022"] for rn in REGION_NAMES
)

# Per-region beta scalar so long-run prevalence tracks 2022 stratification
BETA_REGIONAL = {
    rn: (REGION_DATA[rn]["hiv_2022"] / _NAT_PREV_2022) ** 0.45
    for rn in REGION_NAMES
}

CIRC_PROT = [
    REGION_DATA[rn]["circ"] * CONFIG["circ_efficacy"] for rn in REGION_NAMES
]

# ---------------------------------------------------------------------------
# Risk groups
# ---------------------------------------------------------------------------
N_RISK = 3
RISK_NAMES     = ["Low", "Medium", "High/KP"]
RISK_PROPS     = np.array([0.85, 0.14, 0.01])
RISK_CMULT     = np.array([0.70, 1.60, 52.24])
RISK_INIT_MULTS = np.array([0.06, 1.20, 18.0])


def regional_risk_props(rd):
    """Region-specific risk-group fractions from IBBS survey data."""
    kp   = min(rd["msm_f"] + rd["fsw_f"], 0.06)
    kp2  = np.clip(kp / 0.022 * RISK_PROPS[2], 0.003, 0.08)
    rem  = 1.0 - kp2
    lo   = RISK_PROPS[0] / (RISK_PROPS[0] + RISK_PROPS[1]) * rem
    return np.array([lo, rem - lo, kp2])


def mixing_matrix(props, c_mults, eps=0.20):
    """Activity-proportionate assortative mixing matrix.

    Uses activity shares (pop fraction * contact multiplier) rather than
    raw population shares, so KP (1% pop, 52x contacts) contributes ~39%
    of all contacts.
    """
    act_props = (props * c_mults) / (props * c_mults).sum()
    n = len(props)
    m = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            m[i, j] = (1.0 - eps) * act_props[j] + eps * float(i == j)
    return m


R_PROPS_ALL= np.array(
    [regional_risk_props(REGION_DATA[rn]) for rn in REGION_NAMES]
)
MIX_ALL= np.array(
    [mixing_matrix(R_PROPS_ALL[r], RISK_CMULT, CONFIG["mixing_eps"])
     for r in range(N_REGIONS)]
)

# ---------------------------------------------------------------------------
# AGE GROUP PARAMETERS  (4 strata)
# ---------------------------------------------------------------------------
N_AGE= 4
AGE_NAMES     = ["0-14", "15-24", "25-49", "50+"]

# Cameroon 1985 age pyramid (source)
AGE_PROPS_1985 = np.array([0.44, 0.20, 0.28, 0.08])

# Rate of ageing out of each group (1/width; last group is absorbing)
AGE_RATE = np.array([1 / 14.0, 1 / 10.0, 1 / 25.0, 0.0])

# Background (non-HIV) mortality by age group (per year)
AGE_MU_BACK = np.array([0.008, 0.003, 0.007, 0.030])

# Sexual activity multiplier relative to prime-adult (25-49 = 1.0)
AGE_ACT_MULT = np.array([0.08, 1.35, 1.00, 0.40])

# HIV progression speed modifier (sigma_c x this factor)
AGE_SIGMA_MULT = np.array([0.85, 0.95, 1.00, 1.25])

# HIV mortality modifier (mu_c x this factor)
AGE_MU_HIV_MULT = np.array([0.80, 0.85, 1.00, 1.40])

# Cascade (testing / ART initiation) access modifier
AGE_CASCADE_MULT = np.array([0.60, 0.85, 1.00, 0.75])

# Initial HIV seeding by age (concentrated in sexually-active adults in 1985)
AGE_HIV_INIT_MULT = np.array([0.02, 1.60, 1.40, 0.50])

# ---------------------------------------------------------------------------
# DEMOGRAPHIC RATES  (time-varying, Cameroon 1985-2023)
# Sources, UN WPP 2022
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
# EPIDEMIC PHASE MULTIPLIERS
# ---------------------------------------------------------------------------
def phase_mult(year):
    """
    Return the epidemic-phase transmission multiplier for a given year.

    The multiplier captures background contact-rate trends and behavioural
    shifts not explicitly modelled in the cascade compartments.
    """
    for y0, y1, m in CONFIG["phase_schedule"]:
        if y0 <= year < y1:
            return m
    return CONFIG["phase_schedule"][-1][2]


# ---------------------------------------------------------------------------
# HISTORICAL CASCADE RATES  (time-series interpolated)
# Calibrated from PSN/MINSANTE and EDS data
# ---------------------------------------------------------------------------
_TR_YRS = np.array([1985, 2000, 2005, 2010, 2015, 2020, 2022], dtype=float)
_TR_VAL = np.array([0.01, 0.03, 0.10, 0.25, 0.42, 0.55, 0.64])   # test rate /yr

_AI_YRS = np.array([1985, 2002, 2005, 2010, 2015, 2020, 2022], dtype=float)
_AI_VAL = np.array([0.00, 0.10, 0.25, 0.55, 0.80, 1.00, 1.05])   # ART init rate /yr


def _test_rate_hist(year):
    return float(np.interp(year, _TR_YRS, _TR_VAL, left=0.01, right=0.64))


def _art_init_hist(year):
    return float(np.interp(year, _AI_YRS, _AI_VAL, left=0.00, right=1.05))


# ---------------------------------------------------------------------------
# SCENARIO DEFINITIONS  (3 Cameroon policy scenarios)
# ---------------------------------------------------------------------------
SCENARIOS = {
    "S0_CMR_baseline": {
        "name":      "S0: Cameroon Baseline",
        "desc":      "Status quo + 15% PEPFAR freeze + conflict-as-baseline",
        "color":     "#1565C0",
        "ls":        "-",
        "conf_m":    1.00,          # conflict disruption modifier (1.0 = current)
        "art_cut":   -0.15,         # ART/testing funding change from 2025
        "art_imp":   +0.020,        # annual ART improvement post-2025
        "test_imp":  +0.015,        # annual testing improvement post-2025
        "prep_c":    0.00,          # KP PrEP coverage target (0=none)
        "prep_e":    0.00,          # PrEP efficacy (0=none)
    },
    "S1_CMR_worst": {
        "name":      "S1: Compound Crisis",
        "desc":      "Full 40% PEPFAR cut + conflict escalation (+30% worse)",
        "color":     "#B71C1C",
        "ls":        "--",
        "conf_m":    1.30,
        "art_cut":   -0.40,
        "art_imp":   -0.010,
        "test_imp":  -0.010,
        "prep_c":    0.00,
        "prep_e":    0.00,
    },
    "S2_CMR_best": {
        "name":      "S2: Elimination Acceleration",
        "desc":      "NSP 2026-2030 + lenacapavir PrEP + humanitarian corridors",
        "color":     "#1B5E20",
        "ls":        "-.",
        "conf_m":    0.60,
        "art_cut":   +0.10,
        "art_imp":   +0.045,
        "test_imp":  +0.040,
        "prep_c":    0.80,          # 80% KP PrEP coverage by 2030
        "prep_e":    0.996,         # lenacapavir efficacy (PURPOSE 1/2)
    },
}

# ---------------------------------------------------------------------------
# STATE VECTOR INDEXING
# ---------------------------------------------------------------------------
# Compartment indices (per stratum r, k, s, a):
N_SEX= 2
N_COMP= 7
S_, A_, C_, D_, T_, W_, CN_ = 0, 1, 2, 3, 4, 5, 6
STATE_DIM= N_REGIONS * N_RISK * N_SEX * N_AGE * N_COMP   # = 2016


def ix(r, k, s, a, c):
    """Linear index into the state vector for (region, risk, sex, age, compartment)."""
    return (r * N_RISK * N_SEX * N_AGE * N_COMP
            + k * N_SEX * N_AGE * N_COMP
            + s * N_AGE * N_COMP
            + a * N_COMP + c)


# ---------------------------------------------------------------------------
# INITIAL CONDITIONS  (1985 seed)
# ---------------------------------------------------------------------------
def init_state():
    """
    Initialise the 1985 state vector.

    HIV is seeded primarily in sexually-active adult age groups (15-49),
    concentrated in the KP risk group, and distributed across regions
    according to calibrated 1985 prevalence estimates (back-projected
    from UNAIDS 1990 = 1.0% using a 2.75-year doubling time).
    """
    y = np.zeros(STATE_DIM)
    N_total = CONFIG["N_total"]
    for r, rn in enumerate(REGION_NAMES):
        rd      = REGION_DATA[rn]
        N_r     = N_total * rd["pop_frac"]
        rp      = R_PROPS_ALL[r]
        hiv0    = rd["hiv_1985"]
        for k in range(N_RISK):
            for s in range(N_SEX):
                for a in range(N_AGE):
                    N_rks = N_r * rp[k] * 0.5 * AGE_PROPS_1985[a]
                    h     = min(hiv0 * AGE_HIV_INIT_MULT[a] * RISK_INIT_MULTS[k], 0.90)
                    y[ix(r, k, s, a, S_)] = max(N_rks * (1.0 - h), 0.0)
                    y[ix(r, k, s, a, C_)] = max(N_rks * h, 0.0)
    return y


# ---------------------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------------------
def _conflict_ramp(year, start, ramp_yrs= 2.0):
    """Return a [0, 1] linear ramp for conflict-zone disruption onset."""
    if start is None:
        return 0.0
    return max(0.0, min(1.0, (year - start) / ramp_yrs))


def _get_cascade(year, r, sc,
                 tr_scale= 1.0, art_scale= 1.0):
    """
    Return (test_rate_C, art_init_rate, ltfu) for region r at a given year.

    Applies:
      - Scenario-specific PEPFAR funding adjustments (post-2025)
      - Conflict disruption scaling (permanent, modulated by conf_m)
      - User-supplied uncertainty scale factors
    """
    rn   = REGION_NAMES[r]
    rd   = REGION_DATA[rn]
    ltfu = sc.get("unc_ltfu", CONFIG["art_ltfu"])

    base_tr = _test_rate_hist(year) * tr_scale
    base_ai = _art_init_hist(year) * art_scale

    if year >= 2025:
        yrs_post = year - 2025
        art_mod  = max(0.1, 1.0 + sc["art_cut"] + sc["art_imp"]  * yrs_post)
        test_mod = max(0.1, 1.0 + sc["art_cut"] * 0.5 + sc["test_imp"] * yrs_post)
        base_tr  = _test_rate_hist(year) * test_mod * tr_scale
        base_ai  = _art_init_hist(year)  * art_mod  * art_scale

    # Apply conflict disruption (always-on baseline, scaled by scenario modifier)
    ramp    = _conflict_ramp(year, rd["conflict_start"])
    base_tr *= (1.0 - ramp * rd["test_dis"] * sc["conf_m"])
    base_ai *= (1.0 - ramp * rd["art_dis"]  * sc["conf_m"])

    return max(0.0, base_tr), max(0.0, base_ai), ltfu


def _get_prep(year, k, sc):
    """Return PrEP protection for risk group k at a given year under scenario sc."""
    if k != 2 or year < 2025 or sc["prep_e"] == 0.0:
        return 0.0
    ramp = min(1.0, (year - 2025) / 5.0)    # 5-year ramp to full coverage
    return sc["prep_c"] * ramp * sc["prep_e"]


# ---------------------------------------------------------------------------
# ODE DERIVATIVE FUNCTION FACTORY
# ---------------------------------------------------------------------------
def make_deriv(sc, beta_scale= 1.0, sigma_c_unc= None,
               tr_scale= 1.0, f_vuln= None):
    """
    Return the ODE derivative function for a given scenario and uncertainty band.

    Parameters
    ----------
    sc          : scenario parameter dictionary
    beta_scale  : uncertainty multiplier on BASE_BETA
    sigma_c_unc : override for sigma_chronic (uncertainty)
    tr_scale    : uncertainty scale on testing rate
    f_vuln      : override for female_vulnerability (uncertainty)
    """
    cfg     = CONFIG
    beta0   = cfg["base_beta"] * beta_scale
    sig_c   = sigma_c_unc if sigma_c_unc is not None else cfg["sigma_chronic"]
    fv      = f_vuln if f_vuln is not None else cfg["female_vulnerability"]
    sig_d   = sig_c * 0.5   # diagnosed->AIDS slower (partial care)

    def deriv(t, y):
        year  = cfg["start_year"] + t
        pm    = phase_mult(year)
        beta  = beta0 * pm
        b_r   = birth_rate(year)
        dy    = np.zeros(STATE_DIM)

        for r in range(N_REGIONS):
            rn    = REGION_NAMES[r]
            rp    = R_PROPS_ALL[r]
            mix   = MIX_ALL[r]
            b_reg = BETA_REGIONAL[rn] * beta
            circ  = CIRC_PROT[r]

            # Aggregate infectious density by risk x sex (summed over ages)
            I_m = np.zeros(N_RISK); N_m = np.zeros(N_RISK)
            I_f = np.zeros(N_RISK); N_f = np.zeros(N_RISK)

            for k in range(N_RISK):
                for a in range(N_AGE):
                    act = AGE_ACT_MULT[a]
                    for s, (Ia, Na) in enumerate([(I_m, N_m), (I_f, N_f)]):
                        Av = y[ix(r,k,s,a,A_)]; Cv = y[ix(r,k,s,a,C_)]
                        Dv = y[ix(r,k,s,a,D_)]; Tv = y[ix(r,k,s,a,T_)]
                        Wv = y[ix(r,k,s,a,W_)]; Sv = y[ix(r,k,s,a,S_)]
                        Na[k] += Sv + Av + Cv + Dv + Tv + Wv
                        Ia[k] += act * (cfg["mult_acute"]   * Av
                                      + cfg["mult_chronic"] * Cv
                                      + cfg["mult_diag"]    * Dv
                                      + cfg["mult_art"]     * Tv
                                      + cfg["mult_aids"]    * Wv)

            # Force of infection per risk group x sex
            lambda_M = np.zeros(N_RISK)
            lambda_F = np.zeros(N_RISK)
            for k in range(N_RISK):
                ck = cfg["mean_contacts"] * RISK_CMULT[k]
                for kp in range(N_RISK):
                    m_kk = mix[k, kp]
                    # Heterosexual males (k=0,1): infected from female pool
                    # MSM males (k=2): infected from male pool
                    if k < 2:
                        if N_f[kp] > 0:
                            lambda_M[k] += ck * b_reg * m_kk * I_f[kp] / N_f[kp]
                    else:
                        if N_m[kp] > 0:
                            lambda_M[k] += ck * b_reg * m_kk * I_m[kp] / N_m[kp]
                    # All females: infected from male pool
                    if N_m[kp] > 0:
                        lambda_F[k] += ck * b_reg * m_kk * I_m[kp] / N_m[kp]

            lambda_M *= (1.0 - circ)    # circumcision protects males
            lambda_F *= fv              # female biological vulnerability

            # PrEP for KP (high-risk, k=2) in S2 scenario
            pp = _get_prep(year, 2, sc)
            lambda_M[2] *= (1.0 - pp)
            lambda_F[2] *= (1.0 - pp)
            lambda_M = np.maximum(lambda_M, 0.0)
            lambda_F = np.maximum(lambda_F, 0.0)

            test_C, art_init, ltfu = _get_cascade(year, r, sc, tr_scale)

            N_r_total = N_m.sum() + N_f.sum()
            births_r  = b_r * N_r_total

            # Compartmental ODEs per stratum (r, k, s, a)
            for k in range(N_RISK):
                for s in range(N_SEX):
                    lam = lambda_M[k] if s == 0 else lambda_F[k]

                    for a in range(N_AGE):
                        ag        = AGE_RATE[a]
                        mu_bg     = AGE_MU_BACK[a]
                        sig_c_a   = sig_c  * AGE_SIGMA_MULT[a]
                        sig_d_a   = sig_d  * AGE_SIGMA_MULT[a]
                        mu_hiv_m  = cfg["mu_chronic"] * AGE_MU_HIV_MULT[a]
                        mu_aids_m = cfg["mu_aids"]    * AGE_MU_HIV_MULT[a]
                        tr_a      = test_C   * AGE_CASCADE_MULT[a]
                        ai_a      = art_init * AGE_CASCADE_MULT[a]

                        Sv = y[ix(r,k,s,a,S_)]; Av = y[ix(r,k,s,a,A_)]
                        Cv = y[ix(r,k,s,a,C_)]; Dv = y[ix(r,k,s,a,D_)]
                        Tv = y[ix(r,k,s,a,T_)]; Wv = y[ix(r,k,s,a,W_)]

                        # Births enter youngest susceptibles only
                        bks = births_r * rp[k] * 0.5 if a == 0 else 0.0

                        # Ageing out of this stratum
                        ao_S = ag * Sv; ao_A = ag * Av; ao_C = ag * Cv
                        ao_D = ag * Dv; ao_T = ag * Tv; ao_W = ag * Wv

                        # Ageing in from the previous age stratum
                        ai_S = ai_A = ai_C = ai_D = ai_T = ai_W = 0.0
                        if a > 0:
                            prev_rate = AGE_RATE[a - 1]
                            ai_S = prev_rate * y[ix(r, k, s, a-1, S_)]
                            ai_A = prev_rate * y[ix(r, k, s, a-1, A_)]
                            ai_C = prev_rate * y[ix(r, k, s, a-1, C_)]
                            ai_D = prev_rate * y[ix(r, k, s, a-1, D_)]
                            ai_T = prev_rate * y[ix(r, k, s, a-1, T_)]
                            ai_W = prev_rate * y[ix(r, k, s, a-1, W_)]

                        new_inf = lam * Sv

                        # NOTE: aging-out is handled exclusively via ao_X = ag*Xv.
                        # Do NOT also include ag in the combined rate term -- that
                        # would double-count aging-out and deplete compartments at
                        # twice the correct rate, severely underestimating prevalence.
                        dS = bks - new_inf - mu_bg * Sv + ai_S - ao_S
                        dA = new_inf - (cfg["sigma_acute"] + cfg["mu_acute"] + mu_bg) * Av + ai_A - ao_A
                        dC = cfg["sigma_acute"] * Av - (sig_c_a + tr_a + mu_hiv_m + mu_bg) * Cv + ltfu * Tv + ai_C - ao_C
                        dD = tr_a * Cv - (sig_d_a + ai_a + cfg["mu_diag"] + mu_bg) * Dv + ai_D - ao_D
                        dT = ai_a * Dv - (cfg["mu_art"] + ltfu + mu_bg) * Tv + ai_T - ao_T
                        dW = sig_c_a * Cv + sig_d_a * Dv - (mu_aids_m + mu_bg) * Wv + ai_W - ao_W

                        dy[ix(r,k,s,a,S_)]  += dS
                        dy[ix(r,k,s,a,A_)]  += dA
                        dy[ix(r,k,s,a,C_)]  += dC
                        dy[ix(r,k,s,a,D_)]  += dD
                        dy[ix(r,k,s,a,T_)]  += dT
                        dy[ix(r,k,s,a,W_)]  += dW
                        dy[ix(r,k,s,a,CN_)] += new_inf   # cumulative tracker
        return dy
    return deriv


# ---------------------------------------------------------------------------
# RUNGE-KUTTA 4th-ORDER SOLVER (numpy-only; scipy not required)
# ---------------------------------------------------------------------------
def rk4(deriv, y0, t_end, dt= 0.1):
    """
    Integrate the ODE system using the classical 4th-order Runge-Kutta method.

    Enforces non-negativity after each step (physically required for populations).
    """
    n_steps = int(round(t_end / dt))
    t   = 0.0
    y   = y0.copy()
    ts  = [t]
    ys  = [y.copy()]
    for _ in range(n_steps):
        k1 = deriv(t,          y)
        k2 = deriv(t + dt/2,   y + dt/2 * k1)
        k3 = deriv(t + dt/2,   y + dt/2 * k2)
        k4 = deriv(t + dt,     y + dt   * k3)
        y  = np.maximum(y + (dt / 6) * (k1 + 2*k2 + 2*k3 + k4), 0.0)
        t += dt
        ts.append(t)
        ys.append(y.copy())
    return np.array(ts), np.array(ys)


# ---------------------------------------------------------------------------
# METRICS EXTRACTION
# ---------------------------------------------------------------------------
def extract_metrics(ts, ys,
                    sc_key, band= "central"):
    """
    Aggregate the state vector into annual epidemiological indicators.

    Returns a DataFrame with one row per calendar year containing, sex-disaggregated prevalence, age-stratified prevalence,
    cascade fractions, cumulative new infections, ART count, etc.
    """
    rows  = []
    years = CONFIG["start_year"] + ts

    for ti, yr in enumerate(years):
        yr_r = round(yr)
        if abs(yr - yr_r) > 0.01:   # keep integer years only (fp-safe)
            continue

        y = ys[ti]
        (tot_N, tot_S, tot_A, tot_C, tot_D, tot_T, tot_W, tot_CN,
         prev_m, prev_f, N_m, N_f) = [0.0] * 12

        age_prev = np.zeros(N_AGE)
        age_N    = np.zeros(N_AGE)

        for r in range(N_REGIONS):
            for k in range(N_RISK):
                for s in range(N_SEX):
                    for a in range(N_AGE):
                        Sv = y[ix(r,k,s,a,S_)]; Av = y[ix(r,k,s,a,A_)]
                        Cv = y[ix(r,k,s,a,C_)]; Dv = y[ix(r,k,s,a,D_)]
                        Tv = y[ix(r,k,s,a,T_)]; Wv = y[ix(r,k,s,a,W_)]
                        Nn  = Sv + Av + Cv + Dv + Tv + Wv
                        HIV = Av + Cv + Dv + Tv + Wv
                        tot_N += Nn; tot_S += Sv; tot_A += Av
                        tot_C += Cv; tot_D += Dv; tot_T += Tv
                        tot_W += Wv; tot_CN += y[ix(r,k,s,a,CN_)]
                        age_N[a]    += Nn
                        age_prev[a] += HIV
                        if s == 0: prev_m += HIV; N_m += Nn
                        else:      prev_f += HIV; N_f += Nn

        tot_HIV = tot_A + tot_C + tot_D + tot_T + tot_W
        row = {
            "scenario":       sc_key,
            "band":           band,
            "year":           int(yr_r),
            "population":     tot_N,
            "prevalence":     tot_HIV / tot_N if tot_N > 0 else 0.0,
            "prevalence_m":   prev_m  / N_m   if N_m   > 0 else 0.0,
            "prevalence_f":   prev_f  / N_f   if N_f   > 0 else 0.0,
            "diagnosed_frac": (tot_D + tot_T) / tot_HIV if tot_HIV > 0 else 0.0,
            "art_coverage":   tot_T / tot_HIV            if tot_HIV > 0 else 0.0,
            "art_of_diag":    tot_T / (tot_D + tot_T)   if (tot_D + tot_T) > 0 else 0.0,
            "cum_new_inf":    tot_CN,
            "T_count":        tot_T,
            "C_count":        tot_C,
            "A_count":        tot_A,
        }
        # Age-stratified prevalence
        for a, an in enumerate(AGE_NAMES):
            col = "prev_" + an.replace("-", "_").replace("+", "p")
            row[col] = age_prev[a] / age_N[a] if age_N[a] > 0 else 0.0
        rows.append(row)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# COST-EFFECTIVENESS ANALYSIS
# ---------------------------------------------------------------------------
def compute_cost_effectiveness(dfs,
                               base_key= "S0_CMR_baseline",
                               start_year= 2025,
                               end_year= 2050):
    """
    Compute discounted programme costs and incremental cost-effectiveness ratios.

    Components costed (2023 USD):
      ART:      $300/person-year on treatment
      Testing:  $5/test, assuming 1.5 tests/yr per undiagnosed person
      PrEP LCV: $200/person-year for KP coverage (S2 only, post-2025)

    Returns a DataFrame with one row per scenario.
    """
    dr      = CONFIG["cost_discount_rate"]
    results = []
    df_base = dfs[base_key]

    for sc_key, df in dfs.items():
        sc    = SCENARIOS.get(sc_key, SCENARIOS["S0_CMR_baseline"])
        df_p  = df[(df.year >= start_year) & (df.year <= end_year)].copy()

        cum_art  = cum_test = cum_prep = 0.0
        for _, row in df_p.iterrows():
            disc      = (1 + dr) ** (-(row["year"] - start_year))
            kp_size   = row["population"] * 0.01
            art_c     = row["T_count"] * CONFIG["cost_art_per_yr"]
            test_c    = row["C_count"] * 1.5 * CONFIG["cost_test_per_event"]
            prep_ramp = min(1.0, (row["year"] - 2025) / 5.0) if sc_key == "S2_CMR_best" else 0.0
            prep_c    = kp_size * prep_ramp * sc["prep_c"] * CONFIG["cost_prep_lcv_per_yr"]
            cum_art  += art_c  * disc
            cum_test += test_c * disc
            cum_prep += prep_c * disc

        # Baseline total cost
        base_cost = sum(
            (r["T_count"] * CONFIG["cost_art_per_yr"]
             + r["C_count"] * 1.5 * CONFIG["cost_test_per_event"])
            * (1 + dr) ** (-(r["year"] - start_year))
            for _, r in df_base[(df_base.year >= start_year) & (df_base.year <= end_year)].iterrows()
        )

        cum_cost  = cum_art + cum_test + cum_prep
        incr_cost = cum_cost - base_cost

        # Infections averted at end_year relative to baseline
        inf_sc   = df[df.year == end_year]["cum_new_inf"].values
        inf_base = df_base[df_base.year == end_year]["cum_new_inf"].values
        inf_av   = float(inf_base[0] - inf_sc[0]) if (len(inf_sc) and len(inf_base)) else 0.0

        icer = incr_cost / inf_av if inf_av > 0 else (float("-inf") if incr_cost < 0 else float("inf"))

        results.append({
            "scenario":     sc_key,
            "name":         sc["name"],
            "cum_cost_USD": round(cum_cost,     0),
            "art_cost_USD": round(cum_art,      0),
            "test_cost_USD":round(cum_test,     0),
            "prep_cost_USD":round(cum_prep,     0),
            "incr_cost_USD":round(incr_cost,    0),
            "inf_averted":  round(inf_av,       1),
            "icer_per_inf": round(icer, 2) if abs(icer) < 1e9 else icer,
        })

    return pd.DataFrame(results)


# ---------------------------------------------------------------------------
# PEPFAR SENSITIVITY SWEEP
# ---------------------------------------------------------------------------
def run_pepfar_sweep(dt= 0.2):
    """
    Run S0-baseline-structured scenarios across 7 PEPFAR funding levels.

    Returns a DataFrame with 2030 and 2040 prevalence / ART coverage
    at each funding level.
    """
    rows = []
    t_end = CONFIG["end_year"] - CONFIG["start_year"]

    for pf in PEPFAR_SWEEP_LEVELS:
        sc_mod = dict(SCENARIOS["S0_CMR_baseline"])
        sc_mod["art_cut"] = pf
        # Use central band parameters
        unc = CONFIG["uncertainty_bands"]["central"]
        sc_mod["unc_ltfu"] = unc["ltfu"]
        fn  = make_deriv(sc_mod, beta_scale=unc["beta_scale"],
                         sigma_c_unc=unc["sigma_c"],
                         tr_scale=unc["tr_scale"], f_vuln=unc["f_vuln"])
        ts, ys = rk4(fn, init_state(), t_end, dt=dt)
        df     = extract_metrics(ts, ys, "pepfar_sweep")
        for yr in [2030, 2040]:
            row = df[df.year == yr]
            if len(row):
                rows.append({
                    "pepfar_change_pct": pf * 100,
                    "year":              yr,
                    "prevalence":        row.iloc[0]["prevalence"]    * 100,
                    "art_coverage":      row.iloc[0]["art_coverage"]  * 100,
                })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PARAMETER SENSITIVITY  (tornado chart)
# ---------------------------------------------------------------------------
def run_sensitivity(central_prev_2030, dt= 0.25):
    """
    Compute 2030 prevalence under +/-20% perturbations of key parameters.

    Returns a DataFrame suitable for plotting a tornado chart.
    """
    t_end = 2030 - CONFIG["start_year"]
    sc    = SCENARIOS["S0_CMR_baseline"]
    unc_c = CONFIG["uncertainty_bands"]["central"]

    def _run_prev(overrides):
        beta_sc  = overrides.get("beta_scale",  unc_c["beta_scale"])
        sig_c    = overrides.get("sigma_c",     unc_c["sigma_c"])
        ltfu_v   = overrides.get("ltfu",        unc_c["ltfu"])
        tr_sc    = overrides.get("tr_scale",    unc_c["tr_scale"])
        fv       = overrides.get("f_vuln",      unc_c["f_vuln"])
        sc_local = dict(sc); sc_local["unc_ltfu"] = ltfu_v
        fn = make_deriv(sc_local, beta_scale=beta_sc, sigma_c_unc=sig_c,
                        tr_scale=tr_sc, f_vuln=fv)
        ts, ys = rk4(fn, init_state(), t_end, dt=dt)
        df = extract_metrics(ts, ys, "sa_run")
        r2030 = df[df.year == 2030]
        return r2030.iloc[0]["prevalence"] * 100 if len(r2030) else 0.0

    perturbations = {
        "Base transmission (β)":    ("beta_scale",  0.20),
        "Chronic progression (σC)": ("sigma_c",     0.20),
        "ART loss-to-follow-up":    ("ltfu",        0.50),
        "Female vulnerability":     ("f_vuln",      0.20),
        "Testing rate":             ("tr_scale",    0.20),
    }

    rows = []
    for param_name, (key, pct) in perturbations.items():
        central_val = unc_c.get(key, CONFIG.get(key, 1.0))
        hi_val = _run_prev({key: central_val * (1 + pct)})
        lo_val = _run_prev({key: central_val * (1 - pct)})
        rows.append({
            "parameter":  param_name,
            "pct_change": pct * 100,
            "delta_high": hi_val - central_prev_2030,
            "delta_low":  lo_val - central_prev_2030,
            "abs_range":  abs(hi_val - lo_val),
        })

    return pd.DataFrame(rows).sort_values("abs_range", ascending=True)


# ---------------------------------------------------------------------------
# FIGURE FUNCTIONS
# ---------------------------------------------------------------------------
AUTHOR_TAG = "CAMEPI  |  Author: Nkemngu Blake  |  2026"


def _save(fig, path):
    """Save figure with consistent DPI and tight layout, then close."""
    fig.text(0.99, 0.01, AUTHOR_TAG, ha="right", va="bottom",
             fontsize=6, color="gray", style="italic")
    fig.savefig(path, dpi=CONFIG["dpi"], bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {os.path.basename(path)}")


def fig_01_prevalence_uncertainty(dfs_all, out_dir):
    """Fig 01 -- National HIV prevalence 1985-2070 with 3 uncertainty bands."""
    fig, ax = plt.subplots(figsize=(12, 6))
    CAL_PTS = [(1990, 1.0), (2001, 5.6), (2010, 4.8), (2020, 3.1), (2022, 2.8)]
    ax.scatter([c[0] for c in CAL_PTS], [c[1] for c in CAL_PTS],
               color="black", s=65, zorder=6, label="UNAIDS calibration targets", marker="D")

    for sc_key in SCENARIOS:
        sc = SCENARIOS[sc_key]
        df_c = dfs_all[(sc_key, "central")]
        df_l = dfs_all[(sc_key, "low")]
        df_h = dfs_all[(sc_key, "high")]
        df_c = df_c[(df_c.year >= 1990) & (df_c.year <= 2070)]
        df_l = df_l[(df_l.year >= 1990) & (df_l.year <= 2070)]
        df_h = df_h[(df_h.year >= 1990) & (df_h.year <= 2070)]
        ax.fill_between(df_c.year, df_l.prevalence * 100, df_h.prevalence * 100,
                        color=sc["color"], alpha=0.12)
        ax.plot(df_c.year, df_c.prevalence * 100, color=sc["color"],
                ls=sc["ls"], lw=2.5, label=sc["name"])

    ax.axvline(2025, color="gray", ls=":", lw=1.2, alpha=0.8, label="2025 (PEPFAR adjustment)")
    ax.axvline(2030, color="#F9A825", ls=":", lw=1, alpha=0.8, label="2030 (95-95-95 target)")
    ax.set_xlabel("Year", fontsize=12)
    ax.set_ylabel("HIV Prevalence (%)", fontsize=12)
    ax.set_title("National HIV Prevalence 1985-2070\nCAMEPI | Cameroon", fontsize=13, fontweight="bold")
    ax.set_xlim(1990, 2070); ax.set_ylim(bottom=0)
    ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
    _save(fig, os.path.join(out_dir, "01_prevalence_uncertainty.png"))


def fig_02_age_disaggregated(dfs_central, out_dir):
    """Fig 02 -- Age-stratified HIV prevalence by scenario."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Age-Stratified HIV Prevalence by Scenario\nCAMEPI | Cameroon",
                 fontsize=14, fontweight="bold")
    age_cols = ["prev_0_14", "prev_15_24", "prev_25_49", "prev_50p"]
    age_lbls = ["0-14 years", "15-24 years", "25-49 years", "50+ years"]

    for ai, (ax, acol, albl) in enumerate(zip(axes.flat, age_cols, age_lbls)):
        for sc_key in SCENARIOS:
            sc = SCENARIOS[sc_key]
            df   = dfs_central[sc_key]
            df_p = df[(df.year >= 1990) & (df.year <= 2070)]
            ax.plot(df_p.year, df_p[acol] * 100, color=sc["color"], ls=sc["ls"],
                    lw=2, label=sc["name"])
        ax.axvline(2025, color="gray", ls=":", lw=1, alpha=0.7)
        ax.set_title(albl, fontsize=11, fontweight="bold")
        ax.set_xlabel("Year"); ax.set_ylabel("HIV Prevalence (%)")
        ax.set_xlim(1990, 2070); ax.set_ylim(bottom=0)
        ax.grid(True, alpha=0.25)
        if ai == 0:
            ax.legend(fontsize=8)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "02_age_disaggregated.png"))


def fig_03_sex_incidence(dfs_central, out_dir):
    """Fig 03 -- Male vs female HIV prevalence by scenario."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Sex-Disaggregated HIV Prevalence\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")
    for ax, sc_key in zip(axes, SCENARIOS):
        sc   = SCENARIOS[sc_key]
        df   = dfs_central[sc_key]
        df_p = df[(df.year >= 1990) & (df.year <= 2070)]
        ax.plot(df_p.year, df_p.prevalence_m * 100, color="#1565C0", lw=2, label="Male")
        ax.plot(df_p.year, df_p.prevalence_f * 100, color="#B71C1C", lw=2, label="Female")
        ax.fill_between(df_p.year, df_p.prevalence_m * 100, df_p.prevalence_f * 100,
                        alpha=0.12, color="purple")
        ax.axvline(2025, color="gray", ls=":", lw=1)
        ax.set_title(sc["name"], color=sc["color"], fontsize=10, fontweight="bold")
        ax.set_xlabel("Year"); ax.set_ylabel("Prevalence (%)")
        ax.set_xlim(1990, 2070); ax.set_ylim(bottom=0)
        ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "03_sex_incidence.png"))


def fig_04_treatment_cascade(dfs_central, out_dir):
    """Fig 04 -- Treatment cascade: diagnosed%, ART coverage% over time."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.suptitle("Treatment Cascade Trajectories\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")
    labels_cols = [("Diagnosed (%)", "diagnosed_frac"), ("ART Coverage (%)", "art_coverage")]

    for ax, (lbl, col) in zip(axes, labels_cols):
        for sc_key in SCENARIOS:
            sc = SCENARIOS[sc_key]
            df   = dfs_central[sc_key]
            df_p = df[(df.year >= 2000) & (df.year <= 2070)]
            ax.plot(df_p.year, df_p[col] * 100, color=sc["color"],
                    ls=sc["ls"], lw=2.5, label=sc["name"])
        ax.axhline(95, color="orange", ls="--", lw=1.2, alpha=0.8, label="95% target")
        ax.axhline(77.5, color="gray", ls=":", lw=1, alpha=0.7, label="2022 PSN target 77.5%")
        ax.axvline(2025, color="gray", ls=":", lw=1)
        ax.set_xlabel("Year"); ax.set_ylabel(lbl)
        ax.set_title(lbl); ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
        ax.set_xlim(2000, 2070); ax.set_ylim(0, 105)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "04_treatment_cascade.png"))


def fig_05_cumulative_outcomes(dfs_central, out_dir):
    """Fig 05 -- Cumulative new infections from 1985."""
    fig, ax = plt.subplots(figsize=(12, 6))
    for sc_key in SCENARIOS:
        sc = SCENARIOS[sc_key]
        df   = dfs_central[sc_key]
        df_p = df[(df.year >= 1985) & (df.year <= 2070)]
        ax.plot(df_p.year, df_p.cum_new_inf / 1000, color=sc["color"],
                ls=sc["ls"], lw=2.5, label=sc["name"])
    ax.axvline(2025, color="gray", ls=":", lw=1.2, alpha=0.8, label="2025")
    ax.set_xlabel("Year", fontsize=12); ax.set_ylabel("Cumulative New Infections (thousands)", fontsize=12)
    ax.set_title("Cumulative HIV Infections 1985-2070\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")
    ax.set_xlim(1985, 2070); ax.set_ylim(bottom=0)
    ax.legend(fontsize=10); ax.grid(True, alpha=0.25)
    _save(fig, os.path.join(out_dir, "05_cumulative_outcomes.png"))


def fig_06_cost_effectiveness(ce_df, out_dir):
    """Fig 06 -- Stacked programme costs + ICER."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.suptitle("Cost-Effectiveness Analysis (2025-2050, 3% Discount)\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")

    x      = np.arange(len(ce_df))
    names  = [SCENARIOS[k]["name"] for k in ce_df.scenario]
    colors = [SCENARIOS[k]["color"] for k in ce_df.scenario]

    # Stacked cost bar
    ax = axes[0]
    av = ce_df.art_cost_USD  / 1e6
    tv = ce_df.test_cost_USD / 1e6
    pv = ce_df.prep_cost_USD / 1e6
    ax.bar(x, av, color="#1565C0", alpha=0.85, label="ART ($300/yr)")
    ax.bar(x, tv, bottom=av, color="#F9A825", alpha=0.85, label="Testing ($5/event)")
    ax.bar(x, pv, bottom=av + tv, color="#1B5E20", alpha=0.85, label="PrEP-LCV ($200/yr)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Discounted Cost (Million USD)"); ax.set_title("Cumulative Programme Cost")
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)

    # ICER (skip S0 baseline)
    ax2    = axes[1]
    ce_sub = ce_df[ce_df.scenario != "S0_CMR_baseline"].reset_index(drop=True)
    icer_v = []
    for _, row in ce_sub.iterrows():
        v = row["icer_per_inf"]
        icer_v.append(v / 1000 if (isinstance(v, (int, float)) and abs(v) < 1e9) else 0.0)
    icer_names = [SCENARIOS[k]["name"] for k in ce_sub.scenario]
    icer_clrs  = [SCENARIOS[k]["color"] for k in ce_sub.scenario]
    bars = ax2.barh(range(len(ce_sub)), icer_v, color=icer_clrs, alpha=0.85)
    ax2.set_yticks(range(len(ce_sub))); ax2.set_yticklabels(icer_names, fontsize=9)
    ax2.axvline(0, color="black", lw=0.8)
    ax2.set_xlabel("ICER (USD thousands per infection averted)")
    ax2.set_title("Incremental Cost-Effectiveness vs S0")
    for bar, val in zip(bars, icer_v):
        lbl = f"${val:.1f}k" if abs(val) < 500 else "Dominant" if val < 0 else "N/A"
        ax2.text(val + 0.1, bar.get_y() + bar.get_height() / 2, lbl, va="center", fontsize=9)
    ax2.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "06_cost_effectiveness.png"))


def fig_07_pepfar_sweep(sweep_df, out_dir):
    """Fig 07 -- PEPFAR funding sensitivity sweep."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("PEPFAR Funding Sensitivity Sweep (S0 Baseline Structure)\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")

    for ax, col, lbl in zip(axes,
                            ["prevalence", "art_coverage"],
                            ["HIV Prevalence (%)", "ART Coverage (%)"]):
        for yr, col_yr, ms in [(2030, "#1565C0", "o"), (2040, "#B71C1C", "s")]:
            sub = sweep_df[sweep_df.year == yr].sort_values("pepfar_change_pct")
            ax.plot(sub["pepfar_change_pct"], sub[col], f"{ms}-",
                    color=col_yr, lw=2, ms=7, label=f"{yr}")
        ax.axvline(-15, color="gray", ls=":", lw=1, label="S0 (-15%)")
        ax.axvline(-40, color="#B71C1C", ls=":", lw=1, alpha=0.7, label="S1 (-40%)")
        ax.set_xlabel("PEPFAR Funding Change (%)")
        ax.set_ylabel(lbl); ax.set_title(lbl)
        ax.invert_xaxis()
        ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "07_pepfar_sweep.png"))


def fig_08_sensitivity_tornado(sa_df, central_prev, out_dir):
    """Fig 08 -- Tornado chart of parameter sensitivity on 2030 prevalence."""
    fig, ax = plt.subplots(figsize=(11, 6))
    fig.suptitle(f"Parameter Sensitivity -- Effect on 2030 HIV Prevalence\n"
                 f"CAMEPI | S0 Baseline (central 2030 prev = {central_prev:.2f}%)",
                 fontsize=13, fontweight="bold")
    names   = sa_df["parameter"].tolist()
    hi_vals = sa_df["delta_high"].tolist()
    lo_vals = sa_df["delta_low"].tolist()
    y_pos   = np.arange(len(names))
    ax.barh(y_pos,        hi_vals, height=0.35, align="center", color="#B71C1C", alpha=0.8, label=f"+{sa_df['pct_change'].iloc[0]:.0f}%")
    ax.barh(y_pos - 0.35, lo_vals, height=0.35, align="center", color="#1565C0", alpha=0.8, label=f"−{sa_df['pct_change'].iloc[0]:.0f}%")
    ax.axvline(0, color="black", lw=1.2)
    ax.set_yticks(y_pos - 0.18); ax.set_yticklabels(names, fontsize=10)
    ax.set_xlabel("Change in 2030 HIV Prevalence (percentage points)", fontsize=11)
    ax.legend(fontsize=9); ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "08_sensitivity_tornado.png"))


def fig_09_regional_prevalence(out_dir):
    """Fig 09 -- Regional HIV prevalence bar chart (2022, 12 strata)."""
    CONFLICT = {"North West", "South West", "Far North"}
    regions  = REGION_NAMES[:]
    prev22   = [REGION_DATA[r]["hiv_2022"] * 100 for r in regions]
    sort_idx = np.argsort(prev22)[::-1]
    reg_s    = [regions[i] for i in sort_idx]
    prev_s   = [prev22[i]  for i in sort_idx]
    conf_s   = [regions[i] in CONFLICT for i in sort_idx]
    cols     = ["#B71C1C" if c else "#1565C0" for c in conf_s]

    fig, ax = plt.subplots(figsize=(11, 8))
    bars = ax.barh(np.arange(len(reg_s)), prev_s, height=0.6, color=cols, alpha=0.85)
    for bar, val in zip(bars, prev_s):
        ax.text(val + 0.04, bar.get_y() + bar.get_height() / 2,
                f"{val:.1f}%", va="center", fontsize=9)
    ax.axvline(2.8, color="orange", ls="--", lw=1.5, label="National average 2.8%")
    ax.axvline(5.0, color="red",    ls=":",  lw=1,   alpha=0.6, label="5% high-burden threshold")
    ax.set_yticks(np.arange(len(reg_s))); ax.set_yticklabels(reg_s, fontsize=10)
    ax.set_xlabel("HIV Prevalence (%)", fontsize=11)
    ax.set_title("Regional HIV Prevalence -- Cameroon 2022\nCAMEPI | 12-Stratum Model",
                 fontsize=13, fontweight="bold")
    handles = [mpatches.Patch(color="#B71C1C", alpha=0.85, label="Conflict-affected"),
               mpatches.Patch(color="#1565C0", alpha=0.85, label="Non-conflict"),
               plt.Line2D([0],[0],color="orange",ls="--",lw=1.5,label="National avg 2.8%"),
               plt.Line2D([0],[0],color="red",   ls=":", lw=1,   label="5% threshold")]
    ax.legend(handles=handles, fontsize=9, loc="lower right")
    ax.grid(axis="x", alpha=0.25)
    ax.set_xlim(0, max(prev_s) * 1.25)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "09_regional_prevalence.png"))


def fig_10_scenario_dashboard(dfs_central, ce_df, out_dir):
    """Fig 10 -- 2x3 summary dashboard."""
    fig = plt.figure(figsize=(16, 10))
    fig.suptitle("CAMEPI Scenario Summary Dashboard  |  Cameroon 1985-2070\n"
                 "Author: Nkemngu Blake", fontsize=14, fontweight="bold")

    metrics = [
        ("prevalence",     "HIV Prevalence (%)",            100, (1990, 2070), None),
        ("diagnosed_frac", "Diagnosed (%)",                  100, (2000, 2070), None),
        ("art_coverage",   "ART Coverage (%)",               100, (2000, 2070), None),
        ("prevalence_f",   "Female HIV Prevalence (%)",      100, (1990, 2070), None),
        ("prev_15_24",     "Youth (15-24) Prevalence (%)",  100, (1990, 2070), None),
        ("cum_new_inf",    "Cumul. New Inf (thousands)",   1/1000, (1985, 2070), None),
    ]

    for i, (col, lbl, scale, xlim, _) in enumerate(metrics):
        ax = fig.add_subplot(2, 3, i + 1)
        for sc_key in SCENARIOS:
            sc = SCENARIOS[sc_key]
            df   = dfs_central[sc_key]
            df_p = df[(df.year >= xlim[0]) & (df.year <= xlim[1])]
            ax.plot(df_p.year, df_p[col] * scale, color=sc["color"],
                    ls=sc["ls"], lw=2, label=sc["name"])
        ax.axvline(2025, color="gray", ls=":", lw=0.8, alpha=0.7)
        ax.set_title(lbl, fontsize=10, fontweight="bold")
        ax.set_xlabel("Year", fontsize=8); ax.set_xlim(*xlim)
        ax.set_ylim(bottom=0); ax.grid(True, alpha=0.2)
        if i == 0:
            ax.legend(fontsize=7)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    _save(fig, os.path.join(out_dir, "10_scenario_dashboard.png"))


# ---------------------------------------------------------------------------
# CALIBRATION REPORT
# ---------------------------------------------------------------------------
def write_calibration_report(df_s0, out_dir):
    """
    Write a plain-text calibration report and return its contents.

    Calibration targets come from calibration_data.py (UNAIDS + WDI).
    Each checkpoint has an individual tolerance fraction; +/-30% is used
    where not specified.  The model is NOT expected to produce a perfect
    fit to any single data point -- the goal is to reproduce the epidemic
    trajectory within the uncertainty of source data.
    """
    tol_default = CONFIG.get("mc_accept_tol", 0.30)

    # Use rich checkpoints if calibration_data.py is available
    checkpoints = _CAL_CHECKPOINTS  # list of (year, target_pct, tolerance_frac)

    lines = [
        "CAMEPI Calibration Report",
        f"Author: Nkemngu Blake  |  Run: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"Note= model within +/-tolerance of UNAIDS target.",
        f"      WDI column shows World Bank WDI estimate for reference.",
        "=" * 72,
        f"{'Year':>6}  {'Model%':>8}  {'Target%':>8}  {'WDI%':>7}  {'Error%':>8}  "
        f"{'Tol':>6}  {'Pass':>5}",
        "-" * 72,
    ]

    for yr, tgt, tol in checkpoints:
        row = df_s0[df_s0.year == yr]
        if len(row) == 0:
            continue
        mod     = row.iloc[0]["prevalence"] * 100
        err     = (mod - tgt) / tgt * 100
        wdi_val = _WDI_HIV.get(yr, float("nan"))
        wdi_str = f"{wdi_val:.1f}" if wdi_val == wdi_val else "  N/A"
        flag    = "PASS" if abs(err) <= tol * 100 else "WARN"
        lines.append(
            f"{yr:>6}  {mod:>8.2f}  {tgt:>8.1f}  {wdi_str:>7}  "
            f"{err:>+8.1f}  {tol*100:>5.0f}%  {flag:>5}"
        )

    # Cascade targets from calibration_data.py
    r22  = df_s0[df_s0.year == 2022]
    if len(r22):
        r = r22.iloc[0]
        diag_tgt = _CASCADE_TARGETS.get("diagnosed_of_plhiv",  0.852) * 100
        art_tgt  = _CASCADE_TARGETS.get("art_of_diagnosed",    0.910) * 100
        ov_tgt   = _CASCADE_TARGETS.get("art_of_plhiv",        0.775) * 100
        lines += [
            "",
            "Treatment Cascade 2022 (PSN/MINSANTE + Spectrum):",
            "-" * 72,
            f"  Diagnosed of PLHIV:   {r['diagnosed_frac']*100:5.1f}%  "
            f"(target {diag_tgt:.1f}%)",
            f"  ART of diagnosed:     {r['art_of_diag']*100:5.1f}%  "
            f"(target {art_tgt:.1f}%)",
            f"  Overall ART coverage: {r['art_coverage']*100:5.1f}%  "
            f"(target {ov_tgt:.1f}%)",
        ]

    lines += [
        "",
        "Data sources:",
        "  HIV prevalence targets: UNAIDS 2023 (primary), World Bank WDI 2023 (reference)",
        "  Cascade targets:        PSN/MINSANTE Cameroon 2023, Spectrum Cameroon",
        "  calibration_data.py:    " + ("loaded" if _CAL_DATA_LOADED else "NOT FOUND -- using defaults"),
    ]

    report = "\n".join(lines)
    path   = os.path.join(out_dir, "calibration_report.txt")
    with open(path, "w") as f:
        f.write(report)
    return report


# ---------------------------------------------------------------------------
# MONTE CARLO UNCERTAINTY QUANTIFICATION  (Latin Hypercube Sampling)
# ---------------------------------------------------------------------------
def _latin_hypercube_sample(n, param_bounds):
    """
    Generate N parameter sets using Latin Hypercube Sampling (LHS).

    LHS divides each parameter range into N equal-probability strata and
    draws one sample per stratum (randomly within the stratum), then
    independently permutes each parameter's sample order.  This gives much
    better space coverage than pure random sampling with the same N.

    Parameters
    ----------
    n            : number of samples
    param_bounds : {name: (low, high)} for each parameter
    """
    rng         = np.random.RandomState(CONFIG["rng_seed"] + 99)   # fixed seed
    param_names = list(param_bounds.keys())
    n_p         = len(param_names)
    unit_samp   = np.zeros((n, n_p))

    for j in range(n_p):
        lo_s = np.arange(n) / n
        hi_s = (np.arange(n) + 1) / n
        unit_samp[:, j] = rng.uniform(lo_s, hi_s)   # uniform within each stratum
        rng.shuffle(unit_samp[:, j])                  # independent permutation

    result = []
    for i in range(n):
        samp = {}
        for j, pname in enumerate(param_names):
            lo, hi = param_bounds[pname]
            samp[pname] = lo + unit_samp[i, j] * (hi - lo)
        result.append(samp)
    return result


def run_monte_carlo_lhs(n_samples= None, dt= None):
    """
    Latin Hypercube Sampling Monte Carlo for full parameter-uncertainty quantification.

    A deterministic ODE model like CAMEPI gives an identical trajectory
    for any fixed parameter set.  For scientific validity, the credible
    uncertainty in the *parameters* must be propagated to credible intervals
    on the *outputs*.  This function:

      1. Draws ``n_samples`` parameter sets from plausible epidemiological
         ranges using LHS (better coverage than simple random sampling).
      2. Runs the S0_CMR_baseline scenario from each parameter set.
      3. Returns per-year median, IQR, and 95% credible intervals.

    LHS parameter ranges cover the uncertainty bounds defined in CONFIG plus
    a modest extension to capture structural uncertainty.

    Parameters
    ----------
    n_samples : number of LHS parameter sets (default: CONFIG["mc_samples"])
    dt        : ODE step size (default: CONFIG["mc_dt"], typically 0.2 yr)
    """
    if n_samples is None:
        n_samples = CONFIG["mc_samples"]
    if dt is None:
        dt = CONFIG["mc_dt"]

    # Uncertainty ranges: wider than the 3 pre-defined bands to capture
    # structural parameter uncertainty from calibration literature.
    param_bounds = {
        "beta_scale": (0.70, 1.30),    # +/-30% on base transmission
        "sigma_c":    (1/12, 1/7),     # chronic-to-AIDS rate (8-12 yr mean)
        "ltfu":       (0.03, 0.13),    # ART loss-to-follow-up (/yr)
        "tr_scale":   (0.80, 1.20),    # testing rate scale
        "f_vuln":     (1.20, 1.80),    # female relative susceptibility
    }

    samples = _latin_hypercube_sample(n_samples, param_bounds)
    sc      = SCENARIOS["S0_CMR_baseline"]
    t_end   = CONFIG["end_year"] - CONFIG["start_year"]
    y0      = init_state()

    all_prev  = []
    all_art   = []
    years_ref = None

    for i, samp in enumerate(samples):
        sc_local              = dict(sc)
        sc_local["unc_ltfu"]  = samp["ltfu"]
        fn = make_deriv(sc_local,
                        beta_scale   = samp["beta_scale"],
                        sigma_c_unc  = samp["sigma_c"],
                        tr_scale     = samp["tr_scale"],
                        f_vuln       = samp["f_vuln"])
        ts, ys  = rk4(fn, y0, t_end, dt=dt)
        df      = extract_metrics(ts, ys, "mc_run")

        if years_ref is None:
            years_ref = df["year"].values

        all_prev.append(df["prevalence"].values * 100)
        all_art.append(df["art_coverage"].values * 100)

        if (i + 1) % 5 == 0 or i == n_samples - 1:
            print(f"    MC run {i+1:>{len(str(n_samples))}}/{n_samples} complete")

    prev_arr = np.array(all_prev)   # shape (n_samples, n_years)
    art_arr  = np.array(all_art)

    rows = []
    for j, yr in enumerate(years_ref):
        rows.append({
            "year":       yr,
            "prev_med":   float(np.median(prev_arr[:, j])),
            "prev_lo95":  float(np.percentile(prev_arr[:, j],  2.5)),
            "prev_hi95":  float(np.percentile(prev_arr[:, j], 97.5)),
            "prev_lo50":  float(np.percentile(prev_arr[:, j], 25)),
            "prev_hi50":  float(np.percentile(prev_arr[:, j], 75)),
            "art_med":    float(np.median(art_arr[:, j])),
            "art_lo95":   float(np.percentile(art_arr[:, j],  2.5)),
            "art_hi95":   float(np.percentile(art_arr[:, j], 97.5)),
        })
    return pd.DataFrame(rows)


def fig_11_mc_uncertainty(mc_df, out_dir):
    """
    Fig 11 -- Monte Carlo credible-interval envelope (S0 baseline).

    Shows 95% CI and IQR around the median prevalence trajectory, with
    UNAIDS calibration targets overlaid as black diamonds.
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle(
        f"Monte Carlo Uncertainty Quantification  (LHS, N = {CONFIG['mc_samples']})\n"
        f"CAMEPI  |  S0 Baseline  |  Author: Nkemngu Blake",
        fontsize=13, fontweight="bold"
    )

    # Panel 1: Prevalence
    ax  = axes[0]
    col = "#1565C0"
    ax.fill_between(mc_df.year, mc_df.prev_lo95, mc_df.prev_hi95,
                    color=col, alpha=0.12, label="95% CI")
    ax.fill_between(mc_df.year, mc_df.prev_lo50, mc_df.prev_hi50,
                    color=col, alpha=0.30, label="IQR (25-75%)")
    ax.plot(mc_df.year, mc_df.prev_med, color=col, lw=2.5, label="Median")

    cal_tgts = [(1990, 1.0, "UNAIDS 1990"),
                (2001, 5.6, "UNAIDS peak"),
                (2010, 4.8, "UNAIDS 2010"),
                (2022, 2.8, "UNAIDS 2022")]
    for yr, val, _ in cal_tgts:
        ax.scatter(yr, val, s=80, c="black", zorder=6, marker="D")
    ax.scatter([], [], s=80, c="black", marker="D", label="UNAIDS calibration targets")

    ax.axvline(2025, color="gray", ls=":", lw=1, alpha=0.7)
    ax.set_xlabel("Year", fontsize=11)
    ax.set_ylabel("HIV Prevalence (%)", fontsize=11)
    ax.set_title("HIV Prevalence -- S0 Baseline", fontsize=12)
    ax.set_xlim(1985, 2070)
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.25)

    # Panel 2: ART coverage
    ax  = axes[1]
    col = "#1B5E20"
    ax.fill_between(mc_df.year, mc_df.art_lo95, mc_df.art_hi95,
                    color=col, alpha=0.12, label="95% CI")
    ax.plot(mc_df.year, mc_df.art_med, color=col, lw=2.5, label="Median")
    ax.axhline(77.5, color="orange", ls="--", lw=1.5, label="2022 target 77.5%")
    ax.axhline(95,   color="red",    ls=":",  lw=1.2, label="95-95-95 target")

    ax.axvline(2025, color="gray", ls=":", lw=1, alpha=0.7)
    ax.set_xlabel("Year", fontsize=11)
    ax.set_ylabel("ART Coverage (%)", fontsize=11)
    ax.set_title("ART Coverage -- S0 Baseline", fontsize=12)
    ax.set_xlim(1985, 2070)
    ax.set_ylim(0, 105)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.25)

    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "11_mc_uncertainty.png"))


# ---------------------------------------------------------------------------
# MAIN ORCHESTRATION
# ---------------------------------------------------------------------------
def main():
    """
    Run the complete CAMEPI simulation pipeline:
      1. Create timestamped output directory
      2. Run 9 simulations (3 scenarios x 3 uncertainty bands)
      3. Check calibration
      4. Run PEPFAR sweep (7 funding levels)
      5. Run parameter sensitivity analysis
      6. Generate all 10 figures
      7. Save all CSVs and run config
    """
    np.random.seed(CONFIG["rng_seed"])
    t_start = time.time()

    # Output directory
    stamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(CONFIG["output_root"], f"CAMEPI_{stamp}")
    fig_dir = os.path.join(run_dir, "figures")
    dat_dir = os.path.join(run_dir, "data")
    os.makedirs(fig_dir, exist_ok=True)
    os.makedirs(dat_dir, exist_ok=True)

    print("=" * 64)
    print("  CAMEPI: HIV Epidemic Compartmental Model for Cameroon")
    print("  Author : Nkemngu Blake")
    print(f"  Run    : {stamp}")
    print(f"  Output : {os.path.basename(run_dir)}")
    print("=" * 64)
    print(f"\n  State vector: {N_REGIONS}x{N_RISK}x{N_SEX}x{N_AGE}x{N_COMP} = {STATE_DIM} variables")
    print(f"  Scenarios: {len(SCENARIOS)}  |  Uncertainty bands: 3")
    print(f"  Period: {CONFIG['start_year']}-{CONFIG['end_year']}  (dt={CONFIG['dt']})\n")

    # Step 1: Run 9 simulations (3 scenarios x 3 bands)
    t_end    = CONFIG["end_year"] - CONFIG["start_year"]
    dt       = CONFIG["dt"]
    dfs_all  = {}
    dfs_central = {}
    all_rows = []

    print("  Running 9 simulations (3 scenarios x 3 bands)...")
    y0 = init_state()

    for sc_key, sc in SCENARIOS.items():
        for band, unc in CONFIG["uncertainty_bands"].items():
            sc_local = dict(sc)
            sc_local["unc_ltfu"] = unc["ltfu"]
            fn = make_deriv(sc_local,
                            beta_scale=unc["beta_scale"],
                            sigma_c_unc=unc["sigma_c"],
                            tr_scale=unc["tr_scale"],
                            f_vuln=unc["f_vuln"])
            ts, ys = rk4(fn, y0, t_end, dt=dt)
            df = extract_metrics(ts, ys, sc_key, band=band)
            dfs_all[(sc_key, band)] = df
            all_rows.append(df)

            r22 = df[df.year == 2022]
            prev_str = f"{r22.iloc[0]['prevalence']*100:.2f}%" if len(r22) else "N/A"
            print(f"    {sc['name']:<30}  [{band:>7}]  2022 prev = {prev_str}")

        dfs_central[sc_key] = dfs_all[(sc_key, "central")]

    # Step 2: Calibration check
    print("\n  Calibration (S0 baseline, central band):")
    print(f"    Tolerance: +/-{CONFIG['mc_accept_tol']*100:.0f}% of UNAIDS targets")
    df_s0    = dfs_central["S0_CMR_baseline"]
    cal_rpt  = write_calibration_report(df_s0, dat_dir)
    for line in cal_rpt.split("\n")[3:9]:
        print(f"    {line}")

    # Step 2b: Monte Carlo LHS uncertainty
    print(f"\n  Monte Carlo LHS uncertainty (N={CONFIG['mc_samples']} samples):")
    print(f"    dt={CONFIG['mc_dt']}, scenario=S0_CMR_baseline")
    mc_df = run_monte_carlo_lhs()

    # Step 3: Cost-effectiveness
    print("\n  Computing cost-effectiveness (2025-2050)...")
    ce_df = compute_cost_effectiveness(dfs_central)

    # Step 4: PEPFAR sweep
    print("  Running PEPFAR funding sweep (7 levels)...")
    sweep_df = run_pepfar_sweep(dt=0.2)

    # Step 5: Sensitivity analysis
    print("  Running parameter sensitivity analysis...")
    r30      = df_s0[df_s0.year == 2030]
    c_prev30 = float(r30.iloc[0]["prevalence"] * 100) if len(r30) else 2.5
    sa_df    = run_sensitivity(c_prev30, dt=0.25)

    # Step 6: Save data
    print("\n  Saving data...")
    all_df = pd.concat(all_rows, ignore_index=True)
    all_df.to_csv(os.path.join(dat_dir, "all_results.csv"), index=False)
    cent_df = pd.concat(list(dfs_central.values()), ignore_index=True)
    cent_df.to_csv(os.path.join(dat_dir, "central_results.csv"), index=False)
    ce_df.to_csv(os.path.join(dat_dir, "cost_effectiveness.csv"), index=False)
    sweep_df.to_csv(os.path.join(dat_dir, "pepfar_sweep.csv"), index=False)
    sa_df.to_csv(os.path.join(dat_dir, "sensitivity_analysis.csv"), index=False)
    mc_df.to_csv(os.path.join(dat_dir, "mc_uncertainty.csv"), index=False)
    print(f"    all_results.csv ({len(all_df):,} rows)")
    print(f"    central_results.csv ({len(cent_df):,} rows)")
    print("    cost_effectiveness.csv")
    print("    pepfar_sweep.csv")
    print("    sensitivity_analysis.csv")
    print(f"    mc_uncertainty.csv ({CONFIG['mc_samples']} LHS samples, {len(mc_df)} rows)")

    # Step 7: Save run config
    run_config = {
        "author":     "Nkemngu Blake",
        "run_stamp":  stamp,
        "config":     {k: str(v) if not isinstance(v, (int, float, str, list, dict, bool)) else v
                       for k, v in CONFIG.items()},
        "scenarios":  {k: {kk: vv for kk, vv in v.items() if kk not in ("color","ls")}
                       for k, v in SCENARIOS.items()},
    }
    with open(os.path.join(run_dir, "run_config.json"), "w") as f:
        json.dump(run_config, f, indent=2, default=str)
    print("    run_config.json")

    # Step 8: Generate figures
    print("\n  Generating figures...")
    fig_01_prevalence_uncertainty(dfs_all, fig_dir)
    fig_02_age_disaggregated(dfs_central, fig_dir)
    fig_03_sex_incidence(dfs_central, fig_dir)
    fig_04_treatment_cascade(dfs_central, fig_dir)
    fig_05_cumulative_outcomes(dfs_central, fig_dir)
    fig_06_cost_effectiveness(ce_df, fig_dir)
    fig_07_pepfar_sweep(sweep_df, fig_dir)
    fig_08_sensitivity_tornado(sa_df, c_prev30, fig_dir)
    fig_09_regional_prevalence(fig_dir)
    fig_10_scenario_dashboard(dfs_central, ce_df, fig_dir)
    fig_11_mc_uncertainty(mc_df, fig_dir)
    elapsed = time.time() - t_start
    print(f"\n  [ok]  Complete in {elapsed:.1f}s")
    print(f"  [ok]  Output: {run_dir}\n")


if __name__ == "__main__":
    main()
