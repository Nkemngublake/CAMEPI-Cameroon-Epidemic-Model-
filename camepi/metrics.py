"""
camepi/metrics.py — Extract epidemiological indicators from ODE solution.
"""
import numpy as np
import pandas as pd

from camepi.params import (
    CONFIG, N_REGIONS, N_RISK, N_SEX, N_AGE,
    REGION_NAMES, AGE_NAMES,
    S_, A_, C_, D_, T_, W_, CN_,
)
from camepi.solver import ix


def extract_metrics(ts, ys, sc_key, band="central"):
    """
    Aggregate the state vector into annual epidemiological indicators.

    Returns a DataFrame with one row per calendar year containing
    sex-disaggregated prevalence, age-stratified prevalence, cascade
    fractions, cumulative new infections, ART count, etc.
    """
    rows  = []
    years = CONFIG["start_year"] + ts

    for ti, yr in enumerate(years):
        yr_r = round(yr)
        if abs(yr - yr_r) > 0.01:   # keep integer years only (fp-safe)
            continue

        y = ys[ti]
        (tot_N, tot_S, tot_A, tot_C, tot_D, tot_T_count, tot_W, tot_CN,
         prev_m, prev_f, N_m, N_f) = [0.0] * 12

        age_prev = np.zeros(N_AGE)
        age_N    = np.zeros(N_AGE)

        for r in range(N_REGIONS):
            for k in range(N_RISK):
                for s in range(N_SEX):
                    for a in range(N_AGE):
                        Sv = y[ix(r, k, s, a, S_)]; Av = y[ix(r, k, s, a, A_)]
                        Cv = y[ix(r, k, s, a, C_)]; Dv = y[ix(r, k, s, a, D_)]
                        Tv = y[ix(r, k, s, a, T_)]; Wv = y[ix(r, k, s, a, W_)]
                        Nn  = Sv + Av + Cv + Dv + Tv + Wv
                        HIV = Av + Cv + Dv + Tv + Wv
                        tot_N       += Nn
                        tot_S       += Sv
                        tot_A       += Av
                        tot_C       += Cv
                        tot_D       += Dv
                        tot_T_count += Tv
                        tot_W       += Wv
                        tot_CN      += y[ix(r, k, s, a, CN_)]
                        age_N[a]    += Nn
                        age_prev[a] += HIV
                        if s == 0:
                            prev_m += HIV; N_m += Nn
                        else:
                            prev_f += HIV; N_f += Nn

        tot_HIV = tot_A + tot_C + tot_D + tot_T_count + tot_W
        row = {
            "scenario":       sc_key,
            "band":           band,
            "year":           int(yr_r),
            "population":     tot_N,
            "prevalence":     tot_HIV / tot_N        if tot_N   > 0 else 0.0,
            "prevalence_m":   prev_m  / N_m          if N_m     > 0 else 0.0,
            "prevalence_f":   prev_f  / N_f          if N_f     > 0 else 0.0,
            "diagnosed_frac": (tot_D + tot_T_count) / tot_HIV   if tot_HIV > 0 else 0.0,
            "art_coverage":   tot_T_count / tot_HIV  if tot_HIV > 0 else 0.0,
            "art_of_diag":    tot_T_count / (tot_D + tot_T_count) if (tot_D + tot_T_count) > 0 else 0.0,
            "cum_new_inf":    tot_CN,
            "T_count":        tot_T_count,
            "C_count":        tot_C,
            "A_count":        tot_A,
        }
        # Age-stratified prevalence
        for a, an in enumerate(AGE_NAMES):
            col = "prev_" + an.replace("-", "_").replace("+", "p")
            row[col] = age_prev[a] / age_N[a] if age_N[a] > 0 else 0.0
        rows.append(row)

    return pd.DataFrame(rows)


def lightweight_metrics(y, t):
    """
    Fast single-timestep metric extraction for WebSocket streaming.

    Returns a plain dict (no DataFrame overhead) with the key indicators
    needed for the live chart.
    """
    year = CONFIG["start_year"] + t
    tot_N = tot_A = tot_C = tot_D = tot_T_count = tot_W = tot_CN = 0.0
    N_m = N_f = prev_m = prev_f = 0.0

    for r in range(N_REGIONS):
        for k in range(N_RISK):
            for s in range(N_SEX):
                for a in range(N_AGE):
                    Sv = y[ix(r, k, s, a, S_)]
                    Av = y[ix(r, k, s, a, A_)]
                    Cv = y[ix(r, k, s, a, C_)]
                    Dv = y[ix(r, k, s, a, D_)]
                    Tv = y[ix(r, k, s, a, T_)]
                    Wv = y[ix(r, k, s, a, W_)]
                    Nn = Sv + Av + Cv + Dv + Tv + Wv
                    HIV = Av + Cv + Dv + Tv + Wv
                    tot_N += Nn
                    tot_A += Av
                    tot_C += Cv
                    tot_D += Dv
                    tot_T_count += Tv
                    tot_W += Wv
                    tot_CN += y[ix(r, k, s, a, CN_)]
                    if s == 0:
                        prev_m += HIV; N_m += Nn
                    else:
                        prev_f += HIV; N_f += Nn

    tot_HIV = tot_A + tot_C + tot_D + tot_T_count + tot_W
    return {
        "year": round(year, 2),
        "prevalence":     tot_HIV / tot_N if tot_N > 0 else 0.0,
        "prevalence_m":   prev_m / N_m if N_m > 0 else 0.0,
        "prevalence_f":   prev_f / N_f if N_f > 0 else 0.0,
        "art_coverage":   tot_T_count / tot_HIV if tot_HIV > 0 else 0.0,
        "diagnosed_frac": (tot_D + tot_T_count) / tot_HIV if tot_HIV > 0 else 0.0,
        "population":     tot_N,
        "cum_new_inf":    tot_CN,
    }
