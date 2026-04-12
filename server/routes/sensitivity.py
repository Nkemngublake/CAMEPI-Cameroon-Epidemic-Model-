"""
server/routes/sensitivity.py — Sensitivity analysis endpoints.
"""
import os
from fastapi import APIRouter, HTTPException

from camepi.uncertainty import run_sensitivity
from camepi.figures import fig_sensitivity_tornado
from server.state import app_state
from server.schemas import SensitivityRequest

router = APIRouter(tags=["sensitivity"])


@router.post("/sensitivity")
def run_sensitivity_analysis(req: SensitivityRequest):
    """Run one-at-a-time sensitivity analysis around a given baseline prevalence."""
    dt = req.dt or 0.25
    sa_df = run_sensitivity(req.baseline_prev_2030, dt=dt)
    rows = sa_df.to_dict(orient="records")

    # Optionally save figure
    fig_path = None
    if req.run_id:
        info = app_state.get_run(req.run_id)
        if info:
            fig_dir = os.path.join(info["output_dir"], "figures")
            os.makedirs(fig_dir, exist_ok=True)
            fig_sensitivity_tornado(sa_df, req.baseline_prev_2030, fig_dir)
            fig_path = "figures/sensitivity_tornado.png"

    return {"results": rows, "figure": fig_path, "n_params": len(rows)}
