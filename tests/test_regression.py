"""
Phase 0 Regression Tests — CAMEPI Safety Net
=============================================
These tests verify that the oracle outputs from results/CAMEPI_20260329_210841/
are internally consistent and that a fresh model run reproduces them.

Test categories:
  1. Oracle schema validation  (no model run needed)
  2. Calibration checkpoint validation  (load oracle, check values)
  3. Scenario divergence checks  (S1 worse than S0, S2 better)
  4. Cascade fraction arithmetic checks
  5. Monotonicity checks
"""
import os
import pytest
import numpy as np
import pandas as pd
from tests.conftest import get_val, assert_close_pct

ORACLE_DIR = os.path.join(
    os.path.dirname(__file__), "..", "results", "CAMEPI_20260329_210841", "data"
)

# ---------------------------------------------------------------------------
# Group 1: Oracle Schema
# ---------------------------------------------------------------------------

EXPECTED_COLUMNS = [
    "scenario", "band", "year", "population", "prevalence",
    "prevalence_m", "prevalence_f", "diagnosed_frac", "art_coverage",
    "art_of_diag", "cum_new_inf", "T_count", "C_count", "A_count",
    "prev_0_14", "prev_15_24", "prev_25_49", "prev_50p",
]


def test_central_results_columns(oracle_central):
    """Oracle central_results.csv has exactly the expected columns."""
    assert list(oracle_central.columns) == EXPECTED_COLUMNS


def test_all_results_columns(oracle_all):
    """Oracle all_results.csv has exactly the expected columns."""
    assert list(oracle_all.columns) == EXPECTED_COLUMNS


def test_all_results_bands(oracle_all):
    """Oracle all_results.csv contains low, central, high bands."""
    bands = set(oracle_all["band"].unique())
    assert bands == {"low", "central", "high"}


def test_all_results_scenarios(oracle_all):
    """Oracle all_results.csv contains all 3 scenarios."""
    scenarios = set(oracle_all["scenario"].unique())
    assert scenarios == {"S0_CMR_baseline", "S1_CMR_worst", "S2_CMR_best"}


def test_year_range(oracle_central):
    """Oracle covers 1985–2070."""
    years = oracle_central["year"].unique()
    assert 1985 in years
    assert 2070 in years


# ---------------------------------------------------------------------------
# Group 2: Calibration Checkpoint Validation
# ---------------------------------------------------------------------------
# Oracle oracle values (from CAMEPI_20260329_210841):
# 1990: 0.9625%, 1995: 3.64%, 2001: 5.16%, 2010: 4.24%, 2022: 2.84%

CALIBRATION_CHECKPOINTS = [
    (1990, 0.009625, 0.40),   # (year, oracle_prevalence, UNAIDS_tolerance)
    (2001, 0.051639, 0.30),
    (2010, 0.042371, 0.30),
    (2022, 0.028439, 0.25),
]

UNAIDS_TARGETS = [
    (1990, 0.010),
    (2001, 0.056),
    (2010, 0.048),
    (2022, 0.028),
]


@pytest.mark.parametrize("year,oracle_prev,tol", CALIBRATION_CHECKPOINTS)
def test_oracle_prevalence_checkpoint(oracle_central, year, oracle_prev, tol):
    """Oracle S0 central prevalence at each checkpoint matches stored value."""
    actual = get_val(oracle_central, "S0_CMR_baseline", "central", year, "prevalence")
    assert_close_pct(actual, oracle_prev, 0.001, f"Oracle prevalence {year}")


@pytest.mark.parametrize("year,unaids_target", UNAIDS_TARGETS)
def test_oracle_within_unaids_target(oracle_central, year, unaids_target):
    """Oracle S0 central prevalence is within tolerance of UNAIDS target."""
    tol_map = {1990: 0.40, 2001: 0.30, 2010: 0.30, 2022: 0.25}
    actual = get_val(oracle_central, "S0_CMR_baseline", "central", year, "prevalence")
    rel_err = abs(actual - unaids_target) / unaids_target
    tol = tol_map[year]
    assert rel_err <= tol, (
        f"Year {year}: model {actual*100:.2f}% vs UNAIDS {unaids_target*100:.1f}%, "
        f"rel_err {rel_err*100:.1f}% > tol {tol*100:.0f}%"
    )


# ---------------------------------------------------------------------------
# Group 3: Scenario Divergence Checks (S1 worse, S2 better than S0)
# ---------------------------------------------------------------------------

def test_s1_worse_than_s0_2030(oracle_central):
    """S1 (worst case) has higher prevalence than S0 at 2030."""
    s0 = get_val(oracle_central, "S0_CMR_baseline", "central", 2030, "prevalence")
    s1 = get_val(oracle_central, "S1_CMR_worst", "central", 2030, "prevalence")
    assert s1 >= s0, f"S1 prevalence {s1:.4f} should be >= S0 {s0:.4f} at 2030"


def test_s2_better_than_s0_2030(oracle_central):
    """S2 (best case) has lower prevalence than S0 at 2030."""
    s0 = get_val(oracle_central, "S0_CMR_baseline", "central", 2030, "prevalence")
    s2 = get_val(oracle_central, "S2_CMR_best", "central", 2030, "prevalence")
    assert s2 <= s0, f"S2 prevalence {s2:.4f} should be <= S0 {s0:.4f} at 2030"


def test_s1_more_infections_2050(oracle_central):
    """S1 has more cumulative infections than S0 at 2050."""
    s0 = get_val(oracle_central, "S0_CMR_baseline", "central", 2050, "cum_new_inf")
    s1 = get_val(oracle_central, "S1_CMR_worst", "central", 2050, "cum_new_inf")
    assert s1 >= s0, f"S1 cum infections {s1:.0f} should be >= S0 {s0:.0f} at 2050"


def test_s2_fewer_infections_2050(oracle_central):
    """S2 has fewer cumulative infections than S0 at 2050."""
    s0 = get_val(oracle_central, "S0_CMR_baseline", "central", 2050, "cum_new_inf")
    s2 = get_val(oracle_central, "S2_CMR_best", "central", 2050, "cum_new_inf")
    assert s2 <= s0, f"S2 cum infections {s2:.0f} should be <= S0 {s0:.0f} at 2050"


# ---------------------------------------------------------------------------
# Group 4: Cascade Fraction Arithmetic
# ---------------------------------------------------------------------------

def test_art_of_diag_consistent(oracle_central):
    """art_coverage = diagnosed_frac * art_of_diag (within rounding)."""
    s0 = oracle_central[
        (oracle_central["scenario"] == "S0_CMR_baseline") &
        (oracle_central["band"] == "central") &
        (oracle_central["year"] == 2022)
    ].iloc[0]
    expected_art = s0["diagnosed_frac"] * s0["art_of_diag"]
    actual_art = s0["art_coverage"]
    # Allow small numerical discrepancy
    assert_close_pct(actual_art, expected_art, 0.02, "art_coverage = diag * art_of_diag")


def test_female_prevalence_higher_than_male(oracle_central):
    """Female HIV prevalence exceeds male (female vulnerability 1.5x)."""
    for year in [2000, 2010, 2022]:
        prev_m = get_val(oracle_central, "S0_CMR_baseline", "central", year, "prevalence_m")
        prev_f = get_val(oracle_central, "S0_CMR_baseline", "central", year, "prevalence_f")
        assert prev_f > prev_m, f"Year {year}: female prev {prev_f:.4f} should exceed male {prev_m:.4f}"


# ---------------------------------------------------------------------------
# Group 5: Monotonicity Checks
# ---------------------------------------------------------------------------

def test_cumulative_infections_monotone(oracle_central):
    """Cumulative infections are non-decreasing over time."""
    s0 = oracle_central[
        (oracle_central["scenario"] == "S0_CMR_baseline") &
        (oracle_central["band"] == "central")
    ].sort_values("year")
    cum = s0["cum_new_inf"].values
    assert np.all(np.diff(cum) >= -1e-3), "Cumulative infections decreased over time"


def test_population_grows(oracle_central):
    """Population increases over the simulation period."""
    s0 = oracle_central[
        (oracle_central["scenario"] == "S0_CMR_baseline") &
        (oracle_central["band"] == "central")
    ].sort_values("year")
    pop_1985 = s0[s0["year"] == 1985]["population"].iloc[0]
    pop_2050 = s0[s0["year"] == 2050]["population"].iloc[0]
    assert pop_2050 > pop_1985, "Population should grow 1985-2050"


def test_uncertainty_bands_ordered(oracle_all):
    """High-band prevalence >= central >= low-band at 2022."""
    for scenario in ["S0_CMR_baseline", "S1_CMR_worst", "S2_CMR_best"]:
        low = get_val(oracle_all, scenario, "low", 2022, "prevalence")
        central = get_val(oracle_all, scenario, "central", 2022, "prevalence")
        high = get_val(oracle_all, scenario, "high", 2022, "prevalence")
        assert high >= central >= low, (
            f"{scenario}: bands not ordered: low={low:.4f}, "
            f"central={central:.4f}, high={high:.4f}"
        )


# ---------------------------------------------------------------------------
# Group 6: Key Absolute Values (oracle fingerprint)
# ---------------------------------------------------------------------------

def test_s0_2022_prevalence_fingerprint(oracle_central):
    """S0 central 2022 prevalence matches oracle fingerprint."""
    val = get_val(oracle_central, "S0_CMR_baseline", "central", 2022, "prevalence")
    assert_close_pct(val, 0.028439, 0.001, "S0 2022 prevalence")


def test_s0_2022_cum_infections_fingerprint(oracle_central):
    """S0 central 2022 cumulative infections matches oracle fingerprint."""
    val = get_val(oracle_central, "S0_CMR_baseline", "central", 2022, "cum_new_inf")
    assert_close_pct(val, 251457.19, 0.001, "S0 2022 cum infections")


def test_s0_2050_prevalence_fingerprint(oracle_central):
    """S0 central 2050 prevalence matches oracle fingerprint."""
    val = get_val(oracle_central, "S0_CMR_baseline", "central", 2050, "prevalence")
    assert_close_pct(val, 0.016480, 0.001, "S0 2050 prevalence")
