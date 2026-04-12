"""
camepi/figures.py — All figure-generating functions for CAMEPI.

Each function saves one PNG to out_dir and closes the figure.
Color scheme: S0=#1565C0, S1=#B71C1C, S2=#1B5E20.
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from camepi.params import CONFIG, REGION_NAMES, REGION_DATA, AGE_NAMES
from camepi.scenarios import SCENARIOS


def _save(fig, path):
    """Save figure with consistent DPI and tight layout, then close."""
    fig.savefig(path, dpi=CONFIG["dpi"], bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {os.path.basename(path)}")


def fig_prevalence_uncertainty(dfs_all, out_dir):
    """National HIV prevalence 1985-2070 with 3 uncertainty bands."""
    fig, ax = plt.subplots(figsize=(12, 6))
    CAL_PTS = [(1990, 1.0), (2001, 5.6), (2010, 4.8), (2020, 3.1), (2022, 2.8)]
    ax.scatter([c[0] for c in CAL_PTS], [c[1] for c in CAL_PTS],
               color="black", s=65, zorder=6, label="UNAIDS calibration targets", marker="D")

    for sc_key in SCENARIOS:
        sc   = SCENARIOS[sc_key]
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
    _save(fig, os.path.join(out_dir, "prevalence_uncertainty.png"))


def fig_age_disaggregated(dfs_central, out_dir):
    """Age-stratified HIV prevalence by scenario."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Age-Stratified HIV Prevalence by Scenario\nCAMEPI | Cameroon",
                 fontsize=14, fontweight="bold")
    age_cols = ["prev_0_14", "prev_15_24", "prev_25_49", "prev_50p"]
    age_lbls = ["0-14 years", "15-24 years", "25-49 years", "50+ years"]

    for ai, (ax, acol, albl) in enumerate(zip(axes.flat, age_cols, age_lbls)):
        for sc_key in SCENARIOS:
            sc   = SCENARIOS[sc_key]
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
    _save(fig, os.path.join(out_dir, "age_disaggregated.png"))


def fig_sex_incidence(dfs_central, out_dir):
    """Male vs female HIV prevalence by scenario."""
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
    _save(fig, os.path.join(out_dir, "sex_incidence.png"))


def fig_treatment_cascade(dfs_central, out_dir):
    """Treatment cascade over time."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.suptitle("Treatment Cascade Trajectories\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")
    labels_cols = [("Diagnosed (%)", "diagnosed_frac"), ("ART Coverage (%)", "art_coverage")]

    for ax, (lbl, col) in zip(axes, labels_cols):
        for sc_key in SCENARIOS:
            sc   = SCENARIOS[sc_key]
            df   = dfs_central[sc_key]
            df_p = df[(df.year >= 2000) & (df.year <= 2070)]
            ax.plot(df_p.year, df_p[col] * 100, color=sc["color"],
                    ls=sc["ls"], lw=2.5, label=sc["name"])
        ax.axhline(95,   color="orange", ls="--", lw=1.2, alpha=0.8, label="95% target")
        ax.axhline(77.5, color="gray",   ls=":",  lw=1,   alpha=0.7, label="2022 PSN target 77.5%")
        ax.axvline(2025, color="gray", ls=":", lw=1)
        ax.set_xlabel("Year"); ax.set_ylabel(lbl)
        ax.set_title(lbl); ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
        ax.set_xlim(2000, 2070); ax.set_ylim(0, 105)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "treatment_cascade.png"))


def fig_cumulative_outcomes(dfs_central, out_dir):
    """Cumulative new infections from 1985."""
    fig, ax = plt.subplots(figsize=(12, 6))
    for sc_key in SCENARIOS:
        sc   = SCENARIOS[sc_key]
        df   = dfs_central[sc_key]
        df_p = df[(df.year >= 1985) & (df.year <= 2070)]
        ax.plot(df_p.year, df_p.cum_new_inf / 1000, color=sc["color"],
                ls=sc["ls"], lw=2.5, label=sc["name"])
    ax.axvline(2025, color="gray", ls=":", lw=1.2, alpha=0.8, label="2025")
    ax.set_xlabel("Year", fontsize=12)
    ax.set_ylabel("Cumulative New Infections (thousands)", fontsize=12)
    ax.set_title("Cumulative HIV Infections 1985-2070\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")
    ax.set_xlim(1985, 2070); ax.set_ylim(bottom=0)
    ax.legend(fontsize=10); ax.grid(True, alpha=0.25)
    _save(fig, os.path.join(out_dir, "cumulative_outcomes.png"))


def fig_cost_effectiveness(ce_df, out_dir):
    """Stacked programme costs + ICER."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.suptitle("Cost-Effectiveness Analysis (2025-2050, 3% Discount)\nCAMEPI | Cameroon",
                 fontsize=13, fontweight="bold")

    x      = np.arange(len(ce_df))
    names  = [SCENARIOS[k]["name"] for k in ce_df.scenario]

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
    _save(fig, os.path.join(out_dir, "cost_effectiveness.png"))


def fig_pepfar_sweep(sweep_df, out_dir):
    """PEPFAR funding sensitivity sweep."""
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
        ax.axvline(-15, color="gray",   ls=":", lw=1,   label="S0 (-15%)")
        ax.axvline(-40, color="#B71C1C",ls=":", lw=1, alpha=0.7, label="S1 (-40%)")
        ax.set_xlabel("PEPFAR Funding Change (%)")
        ax.set_ylabel(lbl); ax.set_title(lbl)
        ax.invert_xaxis()
        ax.legend(fontsize=9); ax.grid(True, alpha=0.25)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "pepfar_sweep.png"))


def fig_sensitivity_tornado(sa_df, central_prev, out_dir):
    """Tornado chart of parameter sensitivity on 2030 prevalence."""
    fig, ax = plt.subplots(figsize=(11, 6))
    fig.suptitle(f"Parameter Sensitivity -- Effect on 2030 HIV Prevalence\n"
                 f"CAMEPI | S0 Baseline (central 2030 prev = {central_prev:.2f}%)",
                 fontsize=13, fontweight="bold")
    names   = sa_df["parameter"].tolist()
    hi_vals = sa_df["delta_high"].tolist()
    lo_vals = sa_df["delta_low"].tolist()
    y_pos   = np.arange(len(names))
    ax.barh(y_pos,        hi_vals, height=0.35, align="center",
            color="#B71C1C", alpha=0.8, label=f"+{sa_df['pct_change'].iloc[0]:.0f}%")
    ax.barh(y_pos - 0.35, lo_vals, height=0.35, align="center",
            color="#1565C0", alpha=0.8, label=f"−{sa_df['pct_change'].iloc[0]:.0f}%")
    ax.axvline(0, color="black", lw=1.2)
    ax.set_yticks(y_pos - 0.18); ax.set_yticklabels(names, fontsize=10)
    ax.set_xlabel("Change in 2030 HIV Prevalence (percentage points)", fontsize=11)
    ax.legend(fontsize=9); ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "sensitivity_tornado.png"))


def fig_regional_prevalence(out_dir):
    """Regional HIV prevalence bar chart (2022, 12 strata)."""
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
    _save(fig, os.path.join(out_dir, "regional_prevalence.png"))


def fig_scenario_dashboard(dfs_central, ce_df, out_dir):
    """2x3 summary dashboard."""
    fig = plt.figure(figsize=(16, 10))
    fig.suptitle("CAMEPI Scenario Summary Dashboard  |  Cameroon 1985-2070",
                 fontsize=14, fontweight="bold")

    metrics = [
        ("prevalence",     "HIV Prevalence (%)",           100,   (1990, 2070)),
        ("diagnosed_frac", "Diagnosed (%)",                 100,   (2000, 2070)),
        ("art_coverage",   "ART Coverage (%)",              100,   (2000, 2070)),
        ("prevalence_f",   "Female HIV Prevalence (%)",     100,   (1990, 2070)),
        ("prev_15_24",     "Youth (15-24) Prevalence (%)", 100,   (1990, 2070)),
        ("cum_new_inf",    "Cumul. New Inf (thousands)",  1/1000, (1985, 2070)),
    ]

    for i, (col, lbl, scale, xlim) in enumerate(metrics):
        ax = fig.add_subplot(2, 3, i + 1)
        for sc_key in SCENARIOS:
            sc   = SCENARIOS[sc_key]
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
    _save(fig, os.path.join(out_dir, "scenario_dashboard.png"))


def fig_mc_uncertainty(mc_df, out_dir):
    """Monte Carlo credible-interval envelope (S0 baseline)."""
    from camepi.params import CONFIG as _cfg
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle(
        f"Monte Carlo Uncertainty Quantification  (LHS, N = {_cfg['mc_samples']})\n"
        f"CAMEPI  |  S0 Baseline",
        fontsize=13, fontweight="bold"
    )

    ax  = axes[0]
    col = "#1565C0"
    ax.fill_between(mc_df.year, mc_df.prev_lo95, mc_df.prev_hi95,
                    color=col, alpha=0.12, label="95% CI")
    ax.fill_between(mc_df.year, mc_df.prev_lo50, mc_df.prev_hi50,
                    color=col, alpha=0.30, label="IQR (25-75%)")
    ax.plot(mc_df.year, mc_df.prev_med, color=col, lw=2.5, label="Median")
    cal_tgts = [(1990, 1.0), (2001, 5.6), (2010, 4.8), (2022, 2.8)]
    for yr, val in cal_tgts:
        ax.scatter(yr, val, s=80, c="black", zorder=6, marker="D")
    ax.scatter([], [], s=80, c="black", marker="D", label="UNAIDS calibration targets")
    ax.axvline(2025, color="gray", ls=":", lw=1, alpha=0.7)
    ax.set_xlabel("Year", fontsize=11); ax.set_ylabel("HIV Prevalence (%)", fontsize=11)
    ax.set_title("HIV Prevalence -- S0 Baseline", fontsize=12)
    ax.set_xlim(1985, 2070); ax.set_ylim(bottom=0)
    ax.legend(fontsize=9); ax.grid(True, alpha=0.25)

    ax  = axes[1]
    col = "#1B5E20"
    ax.fill_between(mc_df.year, mc_df.art_lo95, mc_df.art_hi95,
                    color=col, alpha=0.12, label="95% CI")
    ax.plot(mc_df.year, mc_df.art_med, color=col, lw=2.5, label="Median")
    ax.axhline(77.5, color="orange", ls="--", lw=1.5, label="2022 target 77.5%")
    ax.axhline(95,   color="red",    ls=":",  lw=1.2, label="95-95-95 target")
    ax.axvline(2025, color="gray", ls=":", lw=1, alpha=0.7)
    ax.set_xlabel("Year", fontsize=11); ax.set_ylabel("ART Coverage (%)", fontsize=11)
    ax.set_title("ART Coverage -- S0 Baseline", fontsize=12)
    ax.set_xlim(1985, 2070); ax.set_ylim(0, 105)
    ax.legend(fontsize=9); ax.grid(True, alpha=0.25)

    plt.tight_layout()
    _save(fig, os.path.join(out_dir, "mc_uncertainty.png"))
