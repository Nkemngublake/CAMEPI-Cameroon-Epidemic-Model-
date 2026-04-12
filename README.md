# CAMEPi — Cameroon Epidemic Projection Model

A deterministic ODE-based compartmental model simulating the HIV epidemic in Cameroon from **1985 to 2070** under three policy scenarios.

**Author:** Nkemngu Blake  
**Date:** March 2026

---

## Overview

CAMEPi models the spread and control of HIV across Cameroon's 12 epidemiological regions using a system of ordinary differential equations. It is designed for rapid policy scenario analysis, cost-effectiveness evaluation, and PEPFAR funding sensitivity assessment.

### Key Features

- **2,016 state variables**: 12 regions × 3 risk groups × 2 sexes × 4 age groups × 7 compartments
- **Activity-proportionate mixing** with assortative structure (avoids key-population under-representation)
- **Sex-stratified** force of infection with MSM/FSW routing
- **Conflict-as-baseline**: permanent service disruptions in North West, South West, and Far North regions
- **Three policy scenarios** with uncertainty bands (low / central / high)
- **Monte Carlo LHS** uncertainty quantification (30 samples)
- **Cost-effectiveness analysis** (ART, testing, PrEP) with 3% discounting
- **PEPFAR funding sensitivity sweep** across 7 funding levels
- **Parameter sensitivity** tornado analysis

---

## Model Architecture

### Compartments

| Index | Compartment | Description |
|-------|-------------|-------------|
| S (0) | Susceptible | Not infected |
| A (1) | Acute HIV | High viraemia, 8× infectivity |
| C (2) | Chronic HIV | Undiagnosed |
| D (3) | Diagnosed | Not yet on ART (0.5× infectivity) |
| T (4) | On ART | 80.3% suppressed (0.26× infectivity) |
| W (5) | AIDS | Untreated (3× infectivity, high mortality) |
| CN (6) | Cumulative | New infection tracker |

### Regions (12 strata)

Douala, Yaoundé, South, East, Centre, South West, Adamawa, North West, Littoral, West, North, Far North

Yaoundé and Douala are split from Centre/Littoral per PSN/EDS 2018 data.

### Risk Groups

| Group | Population Share | Contact Multiplier |
|-------|-----------------|-------------------|
| Low | 85% | 0.70× |
| Medium | 14% | 1.60× |
| High/KP | 1% | 52.24× |

### Age Groups

| Group | Duration | Activity Multiplier |
|-------|----------|-------------------|
| 0–14 | 14 yr | 0.08× |
| 15–24 | 10 yr | 1.35× |
| 25–49 | 25 yr | 1.00× |
| 50+ | absorbing | 0.40× |

---

## Policy Scenarios

| ID | Description | PEPFAR Impact | Conflict |
|---|---|---|---|
| S0 — Baseline | Status quo + 15% PEPFAR freeze | −15% | Baseline (1.0×) |
| S1 — Worst Case | Full PEPFAR cut + conflict escalation | −40% | 1.30× worse |
| S2 — Best Case | NSP 2026–2030 + LCV PrEP + humanitarian | +10% | 0.60× (corridors) |

---

## Calibration

Calibrated against UNAIDS/WDI prevalence time series and PSN cascade targets:

| Year | Model | UNAIDS Target | WDI Reference |
|------|-------|---------------|---------------|
| 1990 | 0.96% | 1.0% | 0.8% |
| 2001 | 5.16% | 5.6% | 5.0% |
| 2010 | 4.24% | 4.8% | 4.3% |
| 2022 | 2.84% | 2.8% | 2.6% |

---

## Repository Structure

```
├── camepi_model.py          # Legacy monolith retained for reference
├── camepi/                  # Canonical modular model package
│   ├── cli.py               # Main CLI entry point
│   ├── params.py            # Model parameters and structural constants
│   ├── solver.py            # ODE system and RK4 solver
│   ├── metrics.py           # Metric extraction
│   ├── uncertainty.py       # Sensitivity and Monte Carlo utilities
│   ├── figures.py           # Figure generation
│   ├── reporting.py         # Calibration report generation
│   └── pipeline.py          # Shared execution pipeline for CLI and server
├── server/                  # FastAPI backend + WebSocket streaming
├── frontend/                # React + Vite interface
├── data/
├── docs/
├── results/
│   └── CAMEPI_20260329_210841/    # Reference run
│       ├── run_config.json
│       ├── data/
│       │   ├── all_results.csv
│       │   ├── central_results.csv
│       │   ├── cost_effectiveness.csv
│       │   ├── mc_uncertainty.csv
│       │   ├── pepfar_sweep.csv
│       │   ├── sensitivity_analysis.csv
│       │   └── calibration_report.txt
│       └── figures/
│           ├── prevalence_uncertainty.png
│           ├── age_disaggregated.png
│           ├── sex_incidence.png
│           ├── treatment_cascade.png
│           ├── cumulative_outcomes.png
│           ├── cost_effectiveness.png
│           ├── pepfar_sweep.png
│           ├── sensitivity_tornado.png
│           ├── regional_prevalence.png
│           ├── scenario_dashboard.png
│           └── mc_uncertainty.png
└── tests/                   # Regression and API tests
```

---

## Requirements

- Python 3.13+
- NumPy
- Pandas
- Matplotlib
- FastAPI / Uvicorn
- Node.js 22+ for the frontend

No `scipy` dependency — integration uses a custom NumPy-based RK4 solver.

## Usage

```bash
python -m camepi.cli
```

Quick exploratory run:

```bash
python -m camepi.cli --quick --scenario S0_CMR_baseline
```

Start the web interface:

```bash
make server
make frontend
```

Then open `http://localhost:5173`.

Output is written to `results/CAMEPI_YYYYMMDD_HHMMSS/` with all figures, data CSVs, and a reproducible `run_config.json`.

Typical runtime: ~10–12 minutes at `dt=0.1` (9 main runs + PEPFAR sweep + sensitivity + Monte Carlo). Set `dt=0.2` in the CONFIG dict for faster exploration (~5 min).

---

## Data Sources

| Data | Source | Year |
|------|--------|------|
| HIV prevalence by region | EDS Cameroon | 2018 |
| National prevalence trend | UNAIDS / World Bank WDI | 2023 |
| Key population HIV | IBBS Cameroon | 2016/2017 |
| Treatment cascade | PSN/MINSANTE + Spectrum | 2023 |
| Age pyramid | UN WPP | 2022 |
| Birth/death rates | World Bank WDI | 2023 |
| USAID/PEPFAR contracts | USAID database | 2024 |

---

## License

This project is intended for academic and public health research purposes.

## Citation

If you use CAMEPi in your research, please cite:

> Nkemngu Blake (2026). *CAMEPi: A Deterministic Compartmental Model of the HIV Epidemic in Cameroon, 1985–2070.* 
