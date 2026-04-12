"""
server/routes/config.py — CONFIG CRUD endpoints.
"""
import copy

from fastapi import APIRouter

from camepi.params import CONFIG as DEFAULT_CONFIG
from camepi.params import REGION_DATA, REGION_NAMES
from server.state import app_state
from server.schemas import FullConfig

router = APIRouter(tags=["config"])


@router.get("/config")
def get_config():
    """Return the current working CONFIG."""
    return app_state.config


@router.put("/config")
def update_config(body: FullConfig):
    """
    Partial-update the working CONFIG.

    Only supplied sections are merged; others remain unchanged.
    """
    cfg = app_state.config
    if body.simulation:
        for k, v in body.simulation.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.transmission:
        for k, v in body.transmission.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.progression:
        for k, v in body.progression.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.cost:
        for k, v in body.cost.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.mc:
        for k, v in body.mc.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.output:
        for k, v in body.output.model_dump(exclude_none=True).items():
            cfg[k] = v
    if body.phase_schedule is not None:
        cfg["phase_schedule"] = [(p.start, p.end, p.multiplier) for p in body.phase_schedule]
    if body.uncertainty_bands is not None:
        cfg["uncertainty_bands"] = {
            k: v.model_dump() for k, v in body.uncertainty_bands.items()
        }
    app_state.save()
    return cfg


@router.post("/config/reset")
def reset_config():
    """Reset working CONFIG to defaults."""
    app_state.config = copy.deepcopy(DEFAULT_CONFIG)
    app_state.save()
    return app_state.config


@router.get("/regions")
def get_regions():
    """Return all 12 regions with metadata."""
    return {rn: REGION_DATA[rn] for rn in REGION_NAMES}
