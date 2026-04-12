"""
server/routes/figures.py — Figure serving and re-generation endpoints.
"""
import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from server.state import app_state

router = APIRouter(tags=["figures"])

FIGURE_NAMES = [
    "prevalence_uncertainty",
    "age_disaggregated",
    "sex_incidence",
    "treatment_cascade",
    "cumulative_outcomes",
    "cost_effectiveness",
    "pepfar_sweep",
    "sensitivity_tornado",
    "regional_prevalence",
    "scenario_dashboard",
    "mc_uncertainty",
]


@router.get("/figures/available")
def list_figure_names():
    """Return list of all possible figure names."""
    return {"figures": FIGURE_NAMES}


@router.get("/figures/{run_id}")
def list_run_figures(run_id: str):
    """List the generated figures for a specific run."""
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    fig_dir = os.path.join(info["output_dir"], "figures")
    if not os.path.isdir(fig_dir):
        return {"run_id": run_id, "figures": []}
    figs = sorted(f for f in os.listdir(fig_dir) if f.endswith(".png"))
    return {"run_id": run_id, "figures": figs}


@router.get("/figures/{run_id}/{name}")
def get_figure(run_id: str, name: str):
    """Serve a specific figure PNG for a run."""
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    safe_name = os.path.basename(name)
    if not safe_name.endswith(".png"):
        safe_name += ".png"
    path = os.path.join(info["output_dir"], "figures", safe_name)
    if not os.path.isfile(path):
        raise HTTPException(404, f"Figure not found: {safe_name}")
    return FileResponse(path, media_type="image/png")
