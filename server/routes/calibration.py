"""
server/routes/calibration.py — Calibration report endpoints.
"""
import os
from fastapi import APIRouter, HTTPException

from camepi.metrics import extract_metrics
from camepi.reporting import write_calibration_report
from server.state import app_state

router = APIRouter(tags=["calibration"])


@router.get("/calibration/{run_id}")
def get_calibration(run_id: str):
    """Return calibration report text for a completed run."""
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    report_path = os.path.join(info["output_dir"], "data", "calibration_report.txt")
    if not os.path.isfile(report_path):
        raise HTTPException(404, "Calibration report not available — run may not be complete")
    with open(report_path) as f:
        return {"run_id": run_id, "report": f.read()}


@router.post("/calibration/{run_id}/regenerate")
def regenerate_calibration(run_id: str):
    """Re-generate calibration report from stored results."""
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")

    dat_dir = os.path.join(info["output_dir"], "data")
    csv_path = os.path.join(dat_dir, "central_results.csv")
    if not os.path.isfile(csv_path):
        raise HTTPException(400, "No central_results.csv found")

    import pandas as pd
    df = pd.read_csv(csv_path)
    # Filter to S0_CMR_baseline if available
    if "scenario" in df.columns:
        s0 = df[df.scenario == "S0_CMR_baseline"]
        if len(s0):
            df = s0
    write_calibration_report(df, dat_dir)
    report_path = os.path.join(dat_dir, "calibration_report.txt")
    with open(report_path) as f:
        return {"run_id": run_id, "report": f.read()}
