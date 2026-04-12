"""
camepi/scenarios.py — Scenario definitions and uncertainty bands.
"""

# ---------------------------------------------------------------------------
# 3 Cameroon Policy Scenarios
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

# Order for consistent iteration
SCENARIO_KEYS = ["S0_CMR_baseline", "S1_CMR_worst", "S2_CMR_best"]

# ---------------------------------------------------------------------------
# Uncertainty bands (3 per scenario)
# Values match CONFIG["uncertainty_bands"] in params.py
# ---------------------------------------------------------------------------
UNCERTAINTY_BANDS = {
    "low":     {"beta_scale": 0.85, "sigma_c": 1/11, "ltfu": 0.05,
                "tr_scale": 0.90, "f_vuln": 1.35},
    "central": {"beta_scale": 1.00, "sigma_c": 1/9,  "ltfu": 0.08,
                "tr_scale": 1.00, "f_vuln": 1.50},
    "high":    {"beta_scale": 1.15, "sigma_c": 1/7,  "ltfu": 0.11,
                "tr_scale": 1.10, "f_vuln": 1.65},
}

BAND_KEYS = ["low", "central", "high"]
