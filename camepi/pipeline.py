"""Shared execution pipeline for CLI and server orchestration."""
from __future__ import annotations

import json
import os
from datetime import datetime

import pandas as pd

from camepi.figures import (
    fig_prevalence_uncertainty,
    fig_age_disaggregated,
    fig_sex_incidence,
    fig_treatment_cascade,
    fig_cumulative_outcomes,
    fig_cost_effectiveness,
    fig_pepfar_sweep,
    fig_sensitivity_tornado,
    fig_regional_prevalence,
    fig_scenario_dashboard,
    fig_mc_uncertainty,
)
from camepi.metrics import extract_metrics
from camepi.params import CONFIG
from camepi.reporting import write_calibration_report
from camepi.scenarios import SCENARIOS, UNCERTAINTY_BANDS
from camepi.solver import init_state, make_deriv, rk4
from camepi.uncertainty import (
    compute_cost_effectiveness,
    run_monte_carlo_lhs,
    run_pepfar_sweep,
    run_sensitivity,
)


def _simulate(
    config,
    scenario,
    band_params,
    scenario_key,
    band_key,
    dt,
    t_end,
    y0,
):
    sc_local = dict(scenario)
    sc_local["unc_ltfu"] = band_params["ltfu"]
    fn = make_deriv(
        sc_local,
        beta_scale=band_params["beta_scale"],
        sigma_c_unc=band_params["sigma_c"],
        tr_scale=band_params["tr_scale"],
        f_vuln=band_params["f_vuln"],
        config=config,
    )
    ts, ys = rk4(fn, y0, t_end, dt=dt)
    df = extract_metrics(ts, ys, scenario_key, band=band_key)
    return ts, ys, df


def run_pipeline(
    *,
    config=None,
    scenarios=None,
    bands=None,
    dt=None,
    scenario_keys=None,
    output_root=None,
    run_name=None,
    include_mc=True,
    include_figures=True,
    seed_results=None,
):
    """Run the canonical CAMEPI pipeline and persist artifacts."""
    cfg = config or CONFIG
    sc_map = scenarios or SCENARIOS
    band_map = bands or UNCERTAINTY_BANDS
    dt = dt or cfg["dt"]
    sc_keys = scenario_keys or list(sc_map.keys())
    band_keys = list(band_map.keys())
    seed_results = seed_results or {}

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_stamp = run_name or f"CAMEPI_{stamp}"
    root = output_root or cfg["output_root"]
    run_dir = os.path.join(root, run_stamp)
    fig_dir = os.path.join(run_dir, "figures")
    dat_dir = os.path.join(run_dir, "data")
    os.makedirs(fig_dir, exist_ok=True)
    os.makedirs(dat_dir, exist_ok=True)

    t_end = cfg["end_year"] - cfg["start_year"]
    y0 = init_state(config=cfg)
    dfs_all = {}
    dfs_central = {}
    all_rows = []

    for sc_key in sc_keys:
        for band_key in band_keys:
            if (sc_key, band_key) in seed_results:
                ts, ys = seed_results[(sc_key, band_key)]
                df_run = extract_metrics(ts, ys, sc_key, band=band_key)
            else:
                _, _, df_run = _simulate(
                    cfg,
                    sc_map[sc_key],
                    band_map[band_key],
                    sc_key,
                    band_key,
                    dt,
                    t_end,
                    y0,
                )
            dfs_all[(sc_key, band_key)] = df_run
            all_rows.append(df_run)
        dfs_central[sc_key] = dfs_all[(sc_key, "central")]

    all_df = pd.concat(all_rows, ignore_index=True)
    all_df.to_csv(os.path.join(dat_dir, "all_results.csv"), index=False)
    central_df = pd.concat(list(dfs_central.values()), ignore_index=True)
    central_df.to_csv(
        os.path.join(dat_dir, "central_results.csv"),
        index=False,
    )

    if "S0_CMR_baseline" in dfs_central:
        base_key = "S0_CMR_baseline"
    else:
        base_key = next(iter(dfs_central))
    df_s0 = dfs_central[base_key]
    calibration_report = write_calibration_report(df_s0, dat_dir)

    ce_df = compute_cost_effectiveness(
        dfs_central,
        base_key=base_key,
        config=cfg,
        scenarios=sc_map,
    )
    ce_df.to_csv(os.path.join(dat_dir, "cost_effectiveness.csv"), index=False)

    sweep_df = run_pepfar_sweep(
        dt=max(dt, 0.2),
        config=cfg,
        scenarios=sc_map,
        bands=band_map,
    )
    sweep_df.to_csv(os.path.join(dat_dir, "pepfar_sweep.csv"), index=False)

    r30 = df_s0[df_s0.year == 2030]
    c_prev30 = float(r30.iloc[0]["prevalence"] * 100) if len(r30) else 2.5
    sa_df = run_sensitivity(
        c_prev30,
        dt=max(dt, 0.25),
        config=cfg,
        scenarios=sc_map,
        bands=band_map,
    )
    sa_df.to_csv(
        os.path.join(dat_dir, "sensitivity_analysis.csv"),
        index=False,
    )

    mc_df = None
    if include_mc:
        mc_df = run_monte_carlo_lhs(config=cfg, scenarios=sc_map)
        mc_df.to_csv(os.path.join(dat_dir, "mc_uncertainty.csv"), index=False)

    run_config = {
        "run_stamp": run_stamp,
        "config": {
            key: (
                str(value)
                if not isinstance(value, (int, float, str, list, dict, bool))
                else value
            )
            for key, value in cfg.items()
        },
        "scenarios": {
            key: {
                sub_key: sub_value
                for sub_key, sub_value in value.items()
                if sub_key not in ("color", "ls")
            }
            for key, value in sc_map.items()
        },
        "bands": band_map,
    }
    with open(
        os.path.join(run_dir, "run_config.json"),
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(run_config, handle, indent=2, default=str)

    if include_figures:
        fig_prevalence_uncertainty(dfs_all, fig_dir)
        fig_age_disaggregated(dfs_central, fig_dir)
        fig_sex_incidence(dfs_central, fig_dir)
        fig_treatment_cascade(dfs_central, fig_dir)
        fig_cumulative_outcomes(dfs_central, fig_dir)
        fig_cost_effectiveness(ce_df, fig_dir)
        fig_pepfar_sweep(sweep_df, fig_dir)
        fig_sensitivity_tornado(sa_df, c_prev30, fig_dir)
        fig_regional_prevalence(fig_dir)
        fig_scenario_dashboard(dfs_central, ce_df, fig_dir)
        if mc_df is not None:
            fig_mc_uncertainty(mc_df, fig_dir)

    return {
        "run_dir": run_dir,
        "fig_dir": fig_dir,
        "dat_dir": dat_dir,
        "run_stamp": run_stamp,
        "dfs_all": dfs_all,
        "dfs_central": dfs_central,
        "calibration_report": calibration_report,
        "cost_effectiveness": ce_df,
        "pepfar_sweep": sweep_df,
        "sensitivity": sa_df,
        "mc": mc_df,
    }
