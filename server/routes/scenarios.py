"""
server/routes/scenarios.py — Scenario CRUD endpoints.
"""
import copy

from fastapi import APIRouter, HTTPException

from camepi.scenarios import SCENARIOS as DEFAULT_SCENARIOS, SCENARIO_KEYS
from camepi.scenarios import UNCERTAINTY_BANDS as DEFAULT_BANDS, BAND_KEYS
from server.schemas import ScenarioParams, UncertaintyBandParams
from server.state import app_state

router = APIRouter(tags=["scenarios"])


@router.get("/scenarios")
def list_scenarios():
    return app_state.scenarios


@router.get("/scenarios/{key}")
def get_scenario(key: str):
    if key not in app_state.scenarios:
        raise HTTPException(404, f"Scenario '{key}' not found")
    return app_state.scenarios[key]


@router.put("/scenarios/{key}")
def update_scenario(key: str, body: ScenarioParams):
    if key not in app_state.scenarios:
        raise HTTPException(404, f"Scenario '{key}' not found")
    app_state.scenarios[key].update(body.model_dump(exclude_unset=True))
    app_state.save()
    return app_state.scenarios[key]


@router.post("/scenarios")
def create_scenario(key: str, body: ScenarioParams):
    if key in app_state.scenarios:
        raise HTTPException(409, f"Scenario '{key}' already exists")
    app_state.scenarios[key] = body.model_dump()
    app_state.save()
    return app_state.scenarios[key]


@router.delete("/scenarios/{key}")
def delete_scenario(key: str):
    if key not in app_state.scenarios:
        raise HTTPException(404, f"Scenario '{key}' not found")
    if key in DEFAULT_SCENARIOS:
        raise HTTPException(400, "Cannot delete built-in scenarios")
    del app_state.scenarios[key]
    app_state.save()
    return {"deleted": key}


@router.post("/scenarios/reset")
def reset_scenarios():
    app_state.scenarios = copy.deepcopy(DEFAULT_SCENARIOS)
    app_state.bands = copy.deepcopy(DEFAULT_BANDS)
    app_state.save()
    return app_state.scenarios


@router.get("/bands")
def list_bands():
    return app_state.bands


@router.put("/bands/{key}")
def update_band(key: str, body: UncertaintyBandParams):
    if key not in app_state.bands:
        raise HTTPException(404, f"Band '{key}' not found")
    app_state.bands[key] = body.model_dump()
    app_state.save()
    return app_state.bands[key]


def get_scenarios_dict():
    """Access current working scenarios from other modules."""
    return app_state.scenarios


def get_bands_dict():
    """Access current working bands from other modules."""
    return app_state.bands
