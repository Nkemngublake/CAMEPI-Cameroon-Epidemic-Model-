"""
camepi/reporting.py — Calibration report writer.
"""
import os
from datetime import datetime

from camepi.params import CONFIG


def write_calibration_report(df_s0, out_dir):
    """
    Write a plain-text calibration report and return its contents.

    Calibration targets use calibration_data.py when available, otherwise
    fall back to hard-coded UNAIDS checkpoints.

    Parameters
    ----------
    df_s0   : metrics DataFrame for S0_CMR_baseline / central run.
    out_dir : directory to write ``calibration_report.txt``.

    Returns
    -------
    str — full report text.
    """
    # --- try to load calibration data ---
    try:
        from calibration_data import (
            CAL_CHECKPOINTS  as _checkpoints,
            WDI_HIV          as _wdi_hiv,
            CASCADE_TARGETS  as _cascade_tgts,
        )
        cal_loaded = True
    except ImportError:
        _checkpoints = [
            (1990, 1.0,  0.30),
            (1995, 3.0,  0.35),
            (2001, 5.6,  0.25),
            (2005, 5.5,  0.25),
            (2010, 4.8,  0.25),
            (2015, 3.8,  0.25),
            (2020, 3.1,  0.25),
            (2022, 2.8,  0.20),
        ]
        _wdi_hiv     = {1990: 0.8, 2001: 5.0, 2010: 4.3, 2022: 2.6}
        _cascade_tgts = {
            "diagnosed_of_plhiv": 0.852,
            "art_of_diagnosed":   0.910,
            "art_of_plhiv":       0.775,
        }
        cal_loaded = False

    lines = [
        "CAMEPI Calibration Report",
        f"Run: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "Note: model within +/-tolerance of UNAIDS target.",
        "      WDI column shows World Bank WDI estimate for reference.",
        "=" * 72,
        f"{'Year':>6}  {'Model%':>8}  {'Target%':>8}  {'WDI%':>7}  {'Error%':>8}  "
        f"{'Tol':>6}  {'Pass':>5}",
        "-" * 72,
    ]

    for yr, tgt, tol in _checkpoints:
        row = df_s0[df_s0.year == yr]
        if len(row) == 0:
            continue
        mod     = row.iloc[0]["prevalence"] * 100
        err     = (mod - tgt) / tgt * 100
        wdi_val = _wdi_hiv.get(yr, float("nan"))
        wdi_str = f"{wdi_val:.1f}" if wdi_val == wdi_val else "  N/A"
        flag    = "PASS" if abs(err) <= tol * 100 else "WARN"
        lines.append(
            f"{yr:>6}  {mod:>8.2f}  {tgt:>8.1f}  {wdi_str:>7}  "
            f"{err:>+8.1f}  {tol*100:>5.0f}%  {flag:>5}"
        )

    r22 = df_s0[df_s0.year == 2022]
    if len(r22):
        r        = r22.iloc[0]
        diag_tgt = _cascade_tgts.get("diagnosed_of_plhiv", 0.852) * 100
        art_tgt  = _cascade_tgts.get("art_of_diagnosed",   0.910) * 100
        ov_tgt   = _cascade_tgts.get("art_of_plhiv",       0.775) * 100
        lines += [
            "",
            "Treatment Cascade 2022 (PSN/MINSANTE + Spectrum):",
            "-" * 72,
            f"  Diagnosed of PLHIV:   {r['diagnosed_frac']*100:5.1f}%  "
            f"(target {diag_tgt:.1f}%)",
            f"  ART of diagnosed:     {r['art_of_diag']*100:5.1f}%  "
            f"(target {art_tgt:.1f}%)",
            f"  Overall ART coverage: {r['art_coverage']*100:5.1f}%  "
            f"(target {ov_tgt:.1f}%)",
        ]

    lines += [
        "",
        "Data sources:",
        "  HIV prevalence targets: UNAIDS 2023 (primary), World Bank WDI 2023 (reference)",
        "  Cascade targets:        PSN/MINSANTE Cameroon 2023, Spectrum Cameroon",
        f"  calibration_data.py:    {'loaded' if cal_loaded else 'NOT FOUND -- using defaults'}",
    ]

    report = "\n".join(lines)
    path   = os.path.join(out_dir, "calibration_report.txt")
    with open(path, "w") as f:
        f.write(report)
    return report
