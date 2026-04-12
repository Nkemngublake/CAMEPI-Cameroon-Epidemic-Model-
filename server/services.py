"""Shared server services for safe run execution and config merging."""
from __future__ import annotations

import copy
from pathlib import Path

from camepi.pipeline import run_pipeline
from server.state import app_state


SECTION_KEYS = {
    "simulation",
    "transmission",
    "progression",
    "cost",
    "mc",
    "output",
}


def merge_runtime_config(
    base_config: dict,
    overrides: dict | None = None,
) -> dict:
    """Merge grouped or flat config overrides into a flat runtime config copy."""
    cfg = copy.deepcopy(base_config)
    if not overrides:
        return cfg

    for key, value in overrides.items():
        if key in SECTION_KEYS and isinstance(value, dict):
            for sub_key, sub_value in value.items():
                cfg[sub_key] = sub_value
        elif key in {"phase_schedule", "uncertainty_bands"}:
            cfg[key] = value
        else:
            cfg[key] = value
    return cfg


def resolve_output_dir(
    run_name: str,
    requested_output_dir: str | None,
    config: dict,
) -> str:
    """Resolve a run output directory inside the configured output root."""
    output_root = Path(config["output_root"]).expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    if not requested_output_dir:
        candidate = output_root / run_name
    else:
        requested = Path(requested_output_dir).expanduser()
        if requested.is_absolute():
            candidate = requested
        else:
            candidate = output_root / requested
        candidate = candidate.resolve()

    if candidate == output_root or output_root not in candidate.parents:
        raise ValueError(
            "output_dir must resolve to a subdirectory inside output_root"
        )
    return str(candidate)


def complete_pipeline_for_run(
    runner,
    run_id: str,
    req,
    runtime_config: dict,
) -> None:
    """Wait for a primary runner and complete the shared pipeline around it."""
    runner.wait()
    if runner.status != "completed":
        if runner.status == "failed":
            app_state.update_run(run_id, status="failed", error=runner.error)
        return

    info = app_state.get_run(run_id)
    if not info:
        return

    run_dir = Path(info["output_dir"]).resolve()
    result = run_pipeline(
        config=runtime_config,
        scenarios=app_state.scenarios,
        bands=app_state.bands,
        dt=req.dt or runtime_config["dt"],
        scenario_keys=[req.scenario],
        output_root=str(run_dir.parent),
        run_name=run_dir.name,
        include_mc=not req.skip_mc,
        include_figures=not req.skip_figures,
        seed_results={(req.scenario, req.band): (runner.ts, runner.ys)},
    )
    app_state.update_run(
        run_id,
        status="completed",
        progress=1.0,
        output_dir=result["run_dir"],
        finished_at=runner.finished_at,
        error=None,
    )
