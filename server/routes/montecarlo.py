"""
server/routes/montecarlo.py — Monte Carlo LHS endpoints.
"""
import os
from fastapi import APIRouter, HTTPException

from camepi.uncertainty import run_monte_carlo_lhs
from camepi.figures import fig_mc_uncertainty
from server.state import app_state
from server.schemas import MCRequest

router = APIRouter(tags=["monte-carlo"])


@router.post("/monte-carlo")
def run_mc(req: MCRequest):
    """Run Latin Hypercube Sampling Monte Carlo uncertainty analysis."""
    n = req.n_samples or app_state.config.get("mc_samples", 50)
    dt = req.dt or 0.25

    mc_results = run_monte_carlo_lhs(n_samples=n, dt=dt)

    fig_path = None
    if req.run_id:
        info = app_state.get_run(req.run_id)
        if info:
            fig_dir = os.path.join(info["output_dir"], "figures")
            os.makedirs(fig_dir, exist_ok=True)
            fig_mc_uncertainty(mc_results, fig_dir)
            fig_path = "figures/mc_uncertainty.png"

    summary = {
        "n_samples": n,
        "years": mc_results.get("years", []),
        "median": mc_results.get("median", []),
        "p5": mc_results.get("p5", []),
        "p95": mc_results.get("p95", []),
        "figure": fig_path,
    }
    return summary
