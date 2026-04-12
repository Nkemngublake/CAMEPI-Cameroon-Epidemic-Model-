"""
Pytest fixtures for CAMEPI regression tests.

Loads the regression oracle from results/CAMEPI_20260329_210841/
and provides helpers for numeric comparison.
"""
import os
import pytest
import pandas as pd
import numpy as np

ORACLE_DIR = os.path.join(
    os.path.dirname(__file__), "..", "results", "CAMEPI_20260329_210841", "data"
)


@pytest.fixture(scope="session")
def oracle_central():
    """Load central-band oracle results (all 3 scenarios)."""
    path = os.path.join(ORACLE_DIR, "central_results.csv")
    return pd.read_csv(path)


@pytest.fixture(scope="session")
def oracle_all():
    """Load full oracle results (all 3 scenarios × 3 bands)."""
    path = os.path.join(ORACLE_DIR, "all_results.csv")
    return pd.read_csv(path)


@pytest.fixture(scope="session")
def oracle_calib():
    """Load calibration report text."""
    path = os.path.join(ORACLE_DIR, "calibration_report.txt")
    with open(path) as f:
        return f.read()


def get_val(df, scenario, band, year, col):
    """Extract a single scalar value from results DataFrame."""
    mask = (df["scenario"] == scenario) & (df["band"] == band) & (df["year"] == year)
    rows = df[mask]
    assert len(rows) == 1, f"Expected 1 row for {scenario}/{band}/{year}/{col}, got {len(rows)}"
    return float(rows[col].iloc[0])


def assert_close_pct(actual, expected, pct_tol, label=""):
    """Assert |actual - expected| / expected <= pct_tol (fractional, e.g. 0.01 = 1%)."""
    rel_err = abs(actual - expected) / expected if expected != 0 else abs(actual)
    assert rel_err <= pct_tol, (
        f"{label}: actual={actual:.6f}, expected={expected:.6f}, "
        f"rel_err={rel_err*100:.2f}% > tol={pct_tol*100:.1f}%"
    )
