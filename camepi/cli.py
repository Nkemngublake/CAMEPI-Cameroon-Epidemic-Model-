"""
camepi/cli.py — Command-line interface for CAMEPI.

Usage
-----
  python -m camepi.cli                    # full run (all scenarios, all bands)
  python -m camepi.cli --quick            # dt=0.2 for faster exploratory runs
  python -m camepi.cli --scenario S0      # single scenario
  python -m camepi.cli --no-mc            # skip Monte Carlo (saves ~50% runtime)
  python -m camepi.cli --output /tmp/out  # custom output directory
  python -m camepi.cli --calibrate        # calibration check only (no figs)
"""
import argparse
import json
import os
import time
from datetime import datetime

import numpy as np

from camepi.params      import CONFIG, N_REGIONS, N_RISK, N_SEX, N_AGE, N_COMP, STATE_DIM
from camepi.scenarios   import SCENARIOS, UNCERTAINTY_BANDS, SCENARIO_KEYS
from camepi.pipeline    import run_pipeline
from camepi.solver      import init_state, make_deriv, rk4
from camepi.metrics     import extract_metrics
from camepi.reporting   import write_calibration_report


# ---------------------------------------------------------------------------
# MAIN ORCHESTRATOR
# ---------------------------------------------------------------------------
def main(args=None):
    """Run the full CAMEPI pipeline."""
    parser = _make_parser()
    ns     = parser.parse_args(args)

    if ns.calibrate:
        _run_calibrate_only(ns)
        return

    _run_full(ns)


# ---------------------------------------------------------------------------
# ARGUMENT PARSER
# ---------------------------------------------------------------------------
def _make_parser():
    p = argparse.ArgumentParser(
        prog="python -m camepi.cli",
        description="CAMEPI – HIV Epidemic Compartmental Model for Cameroon",
    )
    p.add_argument(
        "--quick", action="store_true",
        help="Use dt=0.2 for faster (but slightly less smooth) runs.",
    )
    p.add_argument(
        "--scenario", metavar="KEY", default=None,
        choices=SCENARIO_KEYS,
        help="Run a single scenario only (default: all 3).",
    )
    p.add_argument(
        "--no-mc", dest="no_mc", action="store_true",
        help="Skip the Monte Carlo LHS uncertainty run.",
    )
    p.add_argument(
        "--output", metavar="DIR", default=None,
        help="Override the output root directory (default: CONFIG['output_root']).",
    )
    p.add_argument(
        "--calibrate", action="store_true",
        help="Run S0-central only and print calibration report; no figures.",
    )
    return p


# ---------------------------------------------------------------------------
# CALIBRATE-ONLY MODE
# ---------------------------------------------------------------------------
def _run_calibrate_only(ns):
    print("CAMEPI calibration-check mode (S0 central)\n")
    sc  = SCENARIOS["S0_CMR_baseline"]
    unc = UNCERTAINTY_BANDS["central"]
    sc_local             = dict(sc)
    sc_local["unc_ltfu"] = unc["ltfu"]
    fn = make_deriv(sc_local,
                    beta_scale  = unc["beta_scale"],
                    sigma_c_unc = unc["sigma_c"],
                    tr_scale    = unc["tr_scale"],
                    f_vuln      = unc["f_vuln"])
    y0        = init_state()
    t_end     = CONFIG["end_year"] - CONFIG["start_year"]
    dt        = 0.2 if ns.quick else CONFIG["dt"]
    ts, ys    = rk4(fn, y0, t_end, dt=dt)
    df        = extract_metrics(ts, ys, "S0_CMR_baseline", "central")

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        report = write_calibration_report(df, tmp)
    print(report)


# ---------------------------------------------------------------------------
# FULL RUN
# ---------------------------------------------------------------------------
def _run_full(ns):
    np.random.seed(CONFIG["rng_seed"])
    t_start = time.time()

    output_root = ns.output or CONFIG["output_root"]
    stamp       = datetime.now().strftime("%Y%m%d_%H%M%S")
    dt       = 0.2 if ns.quick else CONFIG["dt"]
    sc_keys  = [ns.scenario] if ns.scenario else list(SCENARIOS.keys())
    run_name = f"CAMEPI_{stamp}"

    _print_banner(stamp, os.path.join(output_root, run_name), dt)

    print(
        f"  Running {len(sc_keys) * len(UNCERTAINTY_BANDS)} simulations "
        f"({len(sc_keys)} scenarios × {len(UNCERTAINTY_BANDS)} bands)..."
    )
    result = run_pipeline(
        config=CONFIG,
        scenarios=SCENARIOS,
        bands=UNCERTAINTY_BANDS,
        dt=dt,
        scenario_keys=sc_keys,
        output_root=output_root,
        run_name=run_name,
        include_mc=not ns.no_mc,
        include_figures=True,
    )

    print("\n  Calibration report (S0, central):")
    for line in result["calibration_report"].split("\n")[3:10]:
        print(f"    {line}")

    elapsed = time.time() - t_start
    print(f"\n  [ok]  Complete in {elapsed:.1f}s")
    print(f"  [ok]  Output: {result['run_dir']}\n")


# ---------------------------------------------------------------------------
# BANNER
# ---------------------------------------------------------------------------
def _print_banner(stamp, run_dir, dt):
    print("=" * 64)
    print("  CAMEPI: HIV Epidemic Compartmental Model for Cameroon")
    print(f"  Run    : {stamp}")
    print(f"  Output : {os.path.basename(run_dir)}")
    print("=" * 64)
    print(f"\n  State vector: {N_REGIONS}×{N_RISK}×{N_SEX}×{N_AGE}×{N_COMP} = {STATE_DIM} variables")
    print(f"  Scenarios: {len(SCENARIOS)}  |  Uncertainty bands: 3")
    print(f"  Period: {CONFIG['start_year']}-{CONFIG['end_year']}  (dt={dt})\n")


if __name__ == "__main__":
    main()
