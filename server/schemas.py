"""
server/schemas.py — Pydantic models with validation bounds.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# CONFIG sub-models
# ---------------------------------------------------------------------------
class SimulationConfig(BaseModel):
    start_year: int = Field(1985, ge=1970, le=2000)
    end_year: int = Field(2070, ge=2030, le=2100)
    dt: float = Field(0.1, ge=0.01, le=1.0)
    rng_seed: int = Field(2026, ge=0)
    N_total: int = Field(1_000_000, ge=10_000, le=100_000_000)


class TransmissionConfig(BaseModel):
    base_beta: float = Field(0.0025, ge=0.0001, le=0.05)
    mean_contacts: float = Field(4.12, ge=0.1, le=50.0)
    mixing_eps: float = Field(0.20, ge=0.0, le=1.0)
    circ_efficacy: float = Field(0.60, ge=0.0, le=1.0)
    mult_acute: float = Field(8.0, ge=1.0, le=30.0)
    mult_chronic: float = Field(1.0, ge=0.1, le=5.0)
    mult_diag: float = Field(0.50, ge=0.0, le=3.0)
    mult_art: float = Field(0.26, ge=0.0, le=2.0)
    mult_aids: float = Field(3.0, ge=0.1, le=15.0)


class ProgressionConfig(BaseModel):
    sigma_acute: float = Field(4.0, ge=0.5, le=20.0)
    sigma_chronic: float = Field(1 / 9.0, ge=0.01, le=1.0)
    sigma_diag: float = Field(1 / 18.0, ge=0.005, le=0.5)
    mu_acute: float = Field(0.005, ge=0.0, le=0.5)
    mu_chronic: float = Field(0.010, ge=0.0, le=0.5)
    mu_diag: float = Field(0.008, ge=0.0, le=0.5)
    mu_art: float = Field(0.010, ge=0.0, le=0.5)
    mu_aids: float = Field(0.45, ge=0.01, le=2.0)
    art_ltfu: float = Field(0.08, ge=0.0, le=0.5)
    female_vulnerability: float = Field(1.50, ge=0.5, le=5.0)


class CostConfig(BaseModel):
    cost_art_per_yr: float = Field(300, ge=0, le=10_000)
    cost_test_per_event: float = Field(5, ge=0, le=500)
    cost_prep_oral_per_yr: float = Field(150, ge=0, le=5_000)
    cost_prep_lcv_per_yr: float = Field(200, ge=0, le=5_000)
    cost_discount_rate: float = Field(0.03, ge=0.0, le=0.20)


class MCConfig(BaseModel):
    mc_samples: int = Field(30, ge=5, le=500)
    mc_dt: float = Field(0.2, ge=0.05, le=1.0)
    mc_accept_tol: float = Field(0.30, ge=0.05, le=1.0)


class OutputConfig(BaseModel):
    output_root: str = Field("results")
    dpi: int = Field(150, ge=72, le=600)
    figure_format: str = Field("png")


class PhaseEntry(BaseModel):
    start: float
    end: float
    multiplier: float = Field(ge=0.0, le=10.0)


class UncertaintyBandParams(BaseModel):
    beta_scale: float = Field(ge=0.1, le=3.0)
    sigma_c: float = Field(ge=0.01, le=1.0)
    ltfu: float = Field(ge=0.0, le=0.5)
    tr_scale: float = Field(ge=0.1, le=3.0)
    f_vuln: float = Field(ge=0.5, le=5.0)


class FullConfig(BaseModel):
    """Full CONFIG override — all fields optional for partial updates."""
    simulation: Optional[SimulationConfig] = None
    transmission: Optional[TransmissionConfig] = None
    progression: Optional[ProgressionConfig] = None
    cost: Optional[CostConfig] = None
    mc: Optional[MCConfig] = None
    output: Optional[OutputConfig] = None
    phase_schedule: Optional[List[PhaseEntry]] = None
    uncertainty_bands: Optional[Dict[str, UncertaintyBandParams]] = None


# ---------------------------------------------------------------------------
# Scenario model
# ---------------------------------------------------------------------------
class ScenarioParams(BaseModel):
    name: str = ""
    desc: str = ""
    color: str = "#1565C0"
    ls: str = "-"
    conf_m: float = Field(1.0, ge=0.0, le=5.0)
    art_cut: float = Field(-0.15, ge=-1.0, le=1.0)
    art_imp: float = Field(0.02, ge=-0.2, le=0.2)
    test_imp: float = Field(0.015, ge=-0.2, le=0.2)
    prep_c: float = Field(0.0, ge=0.0, le=1.0)
    prep_e: float = Field(0.0, ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Run models
# ---------------------------------------------------------------------------
class RunRequest(BaseModel):
    scenario: str = "S0_CMR_baseline"
    band: str = "central"
    run_name: Optional[str] = None
    output_dir: Optional[str] = None
    config_overrides: Optional[Dict[str, Any]] = None
    dt: Optional[float] = Field(None, ge=0.01, le=1.0)
    skip_mc: bool = False
    skip_figures: bool = False


class RunInfo(BaseModel):
    id: str
    scenario: str
    band: str
    status: str  # "running", "paused", "completed", "failed", "cancelled"
    run_name: str
    output_dir: str
    progress: float = 0.0
    current_year: float = 1985.0
    started_at: str = ""
    finished_at: Optional[str] = None
    error: Optional[str] = None


class StepMetrics(BaseModel):
    year: float
    progress: float
    prevalence: float = 0.0
    prevalence_m: float = 0.0
    prevalence_f: float = 0.0
    art_coverage: float = 0.0
    diagnosed_frac: float = 0.0
    population: float = 0.0
    cum_new_inf: float = 0.0


# ---------------------------------------------------------------------------
# Analysis models
# ---------------------------------------------------------------------------
class SensitivityRequest(BaseModel):
    baseline_prev_2030: float = Field(2.5, ge=0.0, le=50.0)
    dt: float = Field(0.25, ge=0.05, le=1.0)
    run_id: Optional[str] = None


class MCRequest(BaseModel):
    n_samples: Optional[int] = Field(None, ge=5, le=500)
    dt: Optional[float] = Field(None, ge=0.05, le=1.0)
    run_id: Optional[str] = None


class PepfarSweepRequest(BaseModel):
    dt: float = Field(0.2, ge=0.05, le=1.0)
