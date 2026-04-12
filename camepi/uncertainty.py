"""
camepi/uncertainty.py — Uncertainty quantification and sensitivity analysis.

Provides:
  - compute_cost_effectiveness()
  - run_pepfar_sweep()
  - run_sensitivity()
  - _latin_hypercube_sample()
  - run_monte_carlo_lhs()
"""
import numpy as np
import pandas as pd

from camepi.params   import CONFIG, PEPFAR_SWEEP_LEVELS
from camepi.scenarios import SCENARIOS, UNCERTAINTY_BANDS


# ---------------------------------------------------------------------------
# COST-EFFECTIVENESS
# ---------------------------------------------------------------------------
def compute_cost_effectiveness(dfs, base_key="S0_CMR_baseline",
                               start_year=2025, end_year=2050,
                               config=None, scenarios=None):
    """
    Compute discounted programme costs and ICERs relative to baseline.

    Components costed (2023 USD):
      ART:      $300/person-year on treatment
      Testing:  $5/test — 1.5 tests/yr per undiagnosed person
      PrEP LCV: $200/person-year for KP coverage (S2 only, post-2025)

    Parameters
    ----------
    dfs        : {sc_key: DataFrame} from extract_metrics.
    base_key   : scenario used as reference for incremental cost.

    Returns
    -------
    DataFrame with one row per scenario.
    """
    cfg     = config or CONFIG
    sc_map  = scenarios or SCENARIOS
    dr      = cfg["cost_discount_rate"]
    results = []
    df_base = dfs[base_key]

    for sc_key, df in dfs.items():
        sc    = sc_map.get(sc_key, sc_map[base_key])
        df_p  = df[(df.year >= start_year) & (df.year <= end_year)].copy()

        cum_art = cum_test = cum_prep = 0.0
        for _, row in df_p.iterrows():
            disc     = (1 + dr) ** (-(row["year"] - start_year))
            kp_size  = row["population"] * 0.01
            art_c    = row["T_count"] * cfg["cost_art_per_yr"]
            test_c   = row["C_count"] * 1.5 * cfg["cost_test_per_event"]
            prep_ramp = (
                min(1.0, (row["year"] - 2025) / 5.0)
                if sc_key == "S2_CMR_best" else 0.0
            )
            prep_c   = kp_size * prep_ramp * sc["prep_c"] * cfg["cost_prep_lcv_per_yr"]
            cum_art  += art_c  * disc
            cum_test += test_c * disc
            cum_prep += prep_c * disc

        # Baseline total cost (ART + testing only)
        base_cost = sum(
            (r["T_count"] * cfg["cost_art_per_yr"]
             + r["C_count"] * 1.5 * cfg["cost_test_per_event"])
            * (1 + dr) ** (-(r["year"] - start_year))
            for _, r in df_base[
                (df_base.year >= start_year) & (df_base.year <= end_year)
            ].iterrows()
        )

        cum_cost  = cum_art + cum_test + cum_prep
        incr_cost = cum_cost - base_cost

        inf_sc   = df[df.year == end_year]["cum_new_inf"].values
        inf_base = df_base[df_base.year == end_year]["cum_new_inf"].values
        inf_av   = float(inf_base[0] - inf_sc[0]) if (len(inf_sc) and len(inf_base)) else 0.0

        if inf_av > 0:
            icer = incr_cost / inf_av
        elif incr_cost < 0:
            icer = float("-inf")
        else:
            icer = float("inf")

        results.append({
            "scenario":      sc_key,
            "name":          sc["name"],
            "cum_cost_USD":  round(cum_cost,  0),
            "art_cost_USD":  round(cum_art,   0),
            "test_cost_USD": round(cum_test,  0),
            "prep_cost_USD": round(cum_prep,  0),
            "incr_cost_USD": round(incr_cost, 0),
            "inf_averted":   round(inf_av,    1),
            "icer_per_inf":  round(icer, 2) if abs(icer) < 1e9 else icer,
        })

    return pd.DataFrame(results)


# ---------------------------------------------------------------------------
# PEPFAR SENSITIVITY SWEEP
# ---------------------------------------------------------------------------
def run_pepfar_sweep(dt=0.2, config=None, scenarios=None, bands=None,
                     sweep_levels=None):
    """
    Run S0-baseline-structured scenarios across all PEPFAR_SWEEP_LEVELS.

    Returns a DataFrame with 2030 and 2040 prevalence / ART coverage at
    each funding-change level.
    """
    from camepi.solver  import init_state, make_deriv, rk4
    from camepi.metrics import extract_metrics

    rows  = []
    cfg   = config or CONFIG
    sc_map = scenarios or SCENARIOS
    band_map = bands or UNCERTAINTY_BANDS
    levels = sweep_levels or PEPFAR_SWEEP_LEVELS
    t_end = cfg["end_year"] - cfg["start_year"]
    unc   = band_map["central"]

    for pf in levels:
        sc_mod             = dict(sc_map["S0_CMR_baseline"])
        sc_mod["art_cut"]  = pf
        sc_mod["unc_ltfu"] = unc["ltfu"]
        fn = make_deriv(sc_mod,
                        beta_scale  = unc["beta_scale"],
                        sigma_c_unc = unc["sigma_c"],
                        tr_scale    = unc["tr_scale"],
                        f_vuln      = unc["f_vuln"],
                        config      = cfg)
        ts, ys = rk4(fn, init_state(config=cfg), t_end, dt=dt)
        df     = extract_metrics(ts, ys, "pepfar_sweep")

        for yr in [2030, 2040]:
            row = df[df.year == yr]
            if len(row):
                rows.append({
                    "pepfar_change_pct": pf * 100,
                    "year":              yr,
                    "prevalence":        row.iloc[0]["prevalence"]   * 100,
                    "art_coverage":      row.iloc[0]["art_coverage"] * 100,
                })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PARAMETER SENSITIVITY  (tornado chart)
# ---------------------------------------------------------------------------
def run_sensitivity(central_prev_2030, dt=0.25, config=None,
                    scenarios=None, bands=None):
    """
    Compute 2030 prevalence under +/-20% perturbations of key parameters.

    Parameters
    ----------
    central_prev_2030 : baseline S0-central 2030 prevalence (percent).

    Returns
    -------
    DataFrame sorted by absolute impact for tornado chart.
    """
    from camepi.solver  import init_state, make_deriv, rk4
    from camepi.metrics import extract_metrics

    cfg   = config or CONFIG
    sc_map = scenarios or SCENARIOS
    band_map = bands or UNCERTAINTY_BANDS
    t_end = 2030 - cfg["start_year"]
    sc    = sc_map["S0_CMR_baseline"]
    unc_c = band_map["central"]

    def _run_prev(overrides):
        beta_sc = overrides.get("beta_scale", unc_c["beta_scale"])
        sig_c   = overrides.get("sigma_c",    unc_c["sigma_c"])
        ltfu_v  = overrides.get("ltfu",       unc_c["ltfu"])
        tr_sc   = overrides.get("tr_scale",   unc_c["tr_scale"])
        fv      = overrides.get("f_vuln",     unc_c["f_vuln"])
        sc_local             = dict(sc)
        sc_local["unc_ltfu"] = ltfu_v
        fn = make_deriv(sc_local, beta_scale=beta_sc, sigma_c_unc=sig_c,
                        tr_scale=tr_sc, f_vuln=fv, config=cfg)
        ts, ys = rk4(fn, init_state(config=cfg), t_end, dt=dt)
        df     = extract_metrics(ts, ys, "sa_run")
        r2030  = df[df.year == 2030]
        return r2030.iloc[0]["prevalence"] * 100 if len(r2030) else 0.0

    perturbations = {
        "Base transmission (β)":    ("beta_scale", 0.20),
        "Chronic progression (σC)": ("sigma_c",    0.20),
        "ART loss-to-follow-up":    ("ltfu",       0.50),
        "Female vulnerability":     ("f_vuln",     0.20),
        "Testing rate":             ("tr_scale",   0.20),
    }

    rows = []
    for param_name, (key, pct) in perturbations.items():
        central_val = unc_c.get(key, cfg.get(key, 1.0))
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
# LATIN HYPERCUBE SAMPLING
# ---------------------------------------------------------------------------
def _latin_hypercube_sample(n, param_bounds, config=None):
    """
    Generate N parameter sets using Latin Hypercube Sampling.

    Each parameter's range is divided into N equal-probability strata;
    one random sample is drawn per stratum per parameter, then the sample
    order for each parameter is independently permuted.
    """
    cfg         = config or CONFIG
    rng         = np.random.RandomState(cfg["rng_seed"] + 99)
    param_names = list(param_bounds.keys())
    n_p         = len(param_names)
    unit_samp   = np.zeros((n, n_p))

    for j in range(n_p):
        lo_s = np.arange(n) / n
        hi_s = (np.arange(n) + 1) / n
        unit_samp[:, j] = rng.uniform(lo_s, hi_s)
        rng.shuffle(unit_samp[:, j])

    result = []
    for i in range(n):
        samp = {}
        for j, pname in enumerate(param_names):
            lo, hi = param_bounds[pname]
            samp[pname] = lo + unit_samp[i, j] * (hi - lo)
        result.append(samp)
    return result


def run_monte_carlo_lhs(n_samples=None, dt=None, config=None,
                        scenarios=None):
    """
    Run full LHS-based Monte Carlo uncertainty quantification on S0 baseline.

    Returns a DataFrame with per-year median, IQR, and 95% credible intervals
    for prevalence and ART coverage.
    """
    from camepi.solver  import init_state, make_deriv, rk4
    from camepi.metrics import extract_metrics

    cfg    = config or CONFIG
    sc_map = scenarios or SCENARIOS
    if n_samples is None:
        n_samples = cfg["mc_samples"]
    if dt is None:
        dt = cfg["mc_dt"]

    param_bounds = {
        "beta_scale": (0.70, 1.30),
        "sigma_c":    (1/12, 1/7),
        "ltfu":       (0.03, 0.13),
        "tr_scale":   (0.80, 1.20),
        "f_vuln":     (1.20, 1.80),
    }

    samples   = _latin_hypercube_sample(n_samples, param_bounds, config=cfg)
    sc        = sc_map["S0_CMR_baseline"]
    t_end     = cfg["end_year"] - cfg["start_year"]
    y0        = init_state(config=cfg)
    all_prev  = []
    all_art   = []
    years_ref = None

    for i, samp in enumerate(samples):
        sc_local             = dict(sc)
        sc_local["unc_ltfu"] = samp["ltfu"]
        fn = make_deriv(sc_local,
                        beta_scale  = samp["beta_scale"],
                        sigma_c_unc = samp["sigma_c"],
                        tr_scale    = samp["tr_scale"],
                        f_vuln      = samp["f_vuln"],
                        config      = cfg)
        ts, ys = rk4(fn, y0, t_end, dt=dt)
        df     = extract_metrics(ts, ys, "mc_run")

        if years_ref is None:
            years_ref = df["year"].values

        all_prev.append(df["prevalence"].values * 100)
        all_art.append(df["art_coverage"].values * 100)

        if (i + 1) % 5 == 0 or i == n_samples - 1:
            print(f"    MC run {i+1:>{len(str(n_samples))}}/{n_samples} complete")

    prev_arr = np.array(all_prev)
    art_arr  = np.array(all_art)

    rows = []
    for j, yr in enumerate(years_ref):
        rows.append({
            "year":      yr,
            "prev_med":  float(np.median(prev_arr[:, j])),
            "prev_lo95": float(np.percentile(prev_arr[:, j],  2.5)),
            "prev_hi95": float(np.percentile(prev_arr[:, j], 97.5)),
            "prev_lo50": float(np.percentile(prev_arr[:, j], 25)),
            "prev_hi50": float(np.percentile(prev_arr[:, j], 75)),
            "art_med":   float(np.median(art_arr[:, j])),
            "art_lo95":  float(np.percentile(art_arr[:, j],  2.5)),
            "art_hi95":  float(np.percentile(art_arr[:, j], 97.5)),
        })

    return pd.DataFrame(rows)
