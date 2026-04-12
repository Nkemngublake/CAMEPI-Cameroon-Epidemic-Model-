"""server/routes/runs.py — Simulation run lifecycle endpoints."""
import os
import shutil
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from camepi.solver import SimulationRunner
from server.schemas import RunInfo, RunRequest
from server.services import (
    complete_pipeline_for_run,
    merge_runtime_config,
    resolve_output_dir,
)
from server.state import app_state

router = APIRouter(tags=["runs"])


def _get_run_path(run_id: str) -> Path:
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    return Path(info["output_dir"]).resolve()


@router.post("/runs/start")
def start_run(req: RunRequest, background_tasks: BackgroundTasks):
    """Launch a new simulation run."""
    scenarios = app_state.scenarios
    bands = app_state.bands

    if req.scenario not in scenarios:
        raise HTTPException(400, f"Unknown scenario: {req.scenario}")
    if req.band not in bands:
        raise HTTPException(400, f"Unknown band: {req.band}")

    runtime_config = merge_runtime_config(
        app_state.config,
        req.config_overrides,
    )
    dt = req.dt or runtime_config["dt"]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_name = req.run_name or f"CAMEPI_{stamp}"

    try:
        out_dir = resolve_output_dir(run_name, req.output_dir, runtime_config)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    os.makedirs(out_dir, exist_ok=True)
    runner = SimulationRunner(
        scenarios[req.scenario],
        bands[req.band],
        dt=dt,
        config=runtime_config,
    )

    info = {
        "id": runner.id,
        "scenario": req.scenario,
        "band": req.band,
        "status": "running",
        "run_name": run_name,
        "output_dir": str(Path(out_dir).resolve()),
        "progress": 0.0,
        "current_year": runtime_config["start_year"],
        "started_at": datetime.now().isoformat(),
        "finished_at": None,
        "error": None,
    }
    app_state.register_run(runner.id, info)
    app_state.active_runner = runner

    def on_step(metrics):
        app_state.update_run(
            runner.id,
            progress=metrics.get("progress", 0),
            current_year=metrics.get("year", runtime_config["start_year"]),
            status=runner.status,
        )

    runner.on_step = on_step
    runner.start()
    background_tasks.add_task(
        complete_pipeline_for_run,
        runner,
        runner.id,
        req,
        runtime_config,
    )
    return RunInfo(**info)


@router.get("/runs")
def list_runs():
    return app_state.list_runs()


@router.get("/runs/{run_id}")
def get_run(run_id: str):
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    if app_state.active_runner and app_state.active_runner.id == run_id:
        runner = app_state.active_runner
        info["status"] = runner.status
        info["progress"] = runner.progress
        info["current_year"] = runner.current_year
        info["finished_at"] = runner.finished_at
        info["error"] = runner.error
    return info


@router.post("/runs/{run_id}/pause")
def pause_run(run_id: str):
    if not app_state.active_runner or app_state.active_runner.id != run_id:
        raise HTTPException(400, "No active runner for this run")
    app_state.active_runner.pause()
    app_state.update_run(run_id, status="paused")
    return {"status": "paused"}


@router.post("/runs/{run_id}/resume")
def resume_run(run_id: str):
    if not app_state.active_runner or app_state.active_runner.id != run_id:
        raise HTTPException(400, "No active runner for this run")
    app_state.active_runner.resume()
    app_state.update_run(run_id, status="running")
    return {"status": "running"}


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str):
    if not app_state.active_runner or app_state.active_runner.id != run_id:
        raise HTTPException(400, "No active runner for this run")
    app_state.active_runner.cancel()
    app_state.update_run(run_id, status="cancelled")
    return {"status": "cancelled"}


@router.delete("/runs/{run_id}")
def delete_run(run_id: str):
    info = app_state.get_run(run_id)
    if not info:
        raise HTTPException(404, "Run not found")
    if info.get("status") == "running":
        raise HTTPException(
            400,
            "Cannot delete a running simulation; cancel it first",
        )

    run_dir = _get_run_path(run_id)
    output_root = Path(app_state.config["output_root"]).resolve()
    if output_root not in run_dir.parents:
        raise HTTPException(
            400,
            "Refusing to delete a path outside output_root",
        )
    if run_dir.exists():
        shutil.rmtree(run_dir)
    app_state.delete_run(run_id)
    return {"deleted": run_id}


@router.get("/runs/{run_id}/data/{filename}")
def download_run_data(run_id: str, filename: str):
    safe_name = os.path.basename(filename)
    path = _get_run_path(run_id) / "data" / safe_name
    if not path.is_file():
        raise HTTPException(404, f"File not found: {safe_name}")
    return FileResponse(str(path), filename=safe_name)


@router.get("/runs/{run_id}/figures/{filename}")
def get_run_figure(run_id: str, filename: str):
    safe_name = os.path.basename(filename)
    path = _get_run_path(run_id) / "figures" / safe_name
    if not path.is_file():
        raise HTTPException(404, f"Figure not found: {safe_name}")
    return FileResponse(str(path), media_type="image/png")


@router.get("/runs/{run_id}/files")
def list_run_files(run_id: str):
    """List all output files for a completed run."""
    run_dir = _get_run_path(run_id)
    result = {"data": [], "figures": [], "other": []}
    dat_dir = run_dir / "data"
    fig_dir = run_dir / "figures"
    if dat_dir.is_dir():
        result["data"] = sorted(
            item.name for item in dat_dir.iterdir() if item.is_file()
        )
    if fig_dir.is_dir():
        result["figures"] = sorted(
            item.name for item in fig_dir.iterdir() if item.is_file()
        )
    result["other"] = sorted(
        item.name for item in run_dir.iterdir() if item.is_file()
    )
    return result
