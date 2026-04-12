import copy
import uuid

import pytest
from fastapi.testclient import TestClient

from camepi.params import CONFIG
from camepi.scenarios import SCENARIOS, UNCERTAINTY_BANDS
from server.app import app
from server.routes import runs as run_routes
from server import ws_handler
from server.state import app_state


class FakeRunner:
    def __init__(self, sc, band_params, dt=0.1, on_step=None, config=None):
        self.id = uuid.uuid4().hex[:12]
        self.sc = sc
        self.band_params = band_params
        self.dt = dt
        self.on_step = on_step
        self.config = config or CONFIG
        self.status = "pending"
        self.progress = 0.0
        self.current_year = self.config["start_year"]
        self.finished_at = None
        self.error = None
        self.ts = []
        self.ys = []

    def start(self):
        self.status = "running"
        if self.on_step:
            self.progress = 0.1
            self.on_step({
                "year": self.current_year,
                "progress": self.progress,
                "prevalence": 0.01,
                "art_coverage": 0.2,
            })

    def pause(self):
        self.status = "paused"

    def resume(self):
        self.status = "running"

    def cancel(self):
        self.status = "cancelled"

    def wait(self, timeout=None):
        return None


@pytest.fixture
def client(tmp_path):
    app_state.config = copy.deepcopy(CONFIG)
    app_state.config["output_root"] = str(tmp_path / "results")
    app_state.scenarios = copy.deepcopy(SCENARIOS)
    app_state.bands = copy.deepcopy(UNCERTAINTY_BANDS)
    app_state.runs = {}
    app_state.active_runner = None
    app_state._state_file = tmp_path / ".server_state.json"
    app_state.save()
    return TestClient(app)


@pytest.fixture
def fake_runner_env(monkeypatch):
    monkeypatch.setattr(run_routes, "SimulationRunner", FakeRunner)
    monkeypatch.setattr(
        run_routes,
        "complete_pipeline_for_run",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(ws_handler, "SimulationRunner", FakeRunner)


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_config_update_roundtrip(client):
    response = client.put(
        "/api/config",
        json={"simulation": {"start_year": 1990, "end_year": 2060}},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["start_year"] == 1990
    assert body["end_year"] == 2060


def test_start_run_rejects_output_outside_output_root(client, tmp_path):
    outside = tmp_path.parent / "outside-results"
    response = client.post(
        "/api/runs/start",
        json={
            "scenario": "S0_CMR_baseline",
            "band": "central",
            "output_dir": str(outside),
            "skip_mc": True,
            "skip_figures": True,
        },
    )
    assert response.status_code == 400
    assert "output_dir" in response.text


def test_run_control_endpoints(client, fake_runner_env):
    start = client.post(
        "/api/runs/start",
        json={
            "scenario": "S0_CMR_baseline",
            "band": "central",
            "skip_mc": True,
            "skip_figures": True,
        },
    )
    assert start.status_code == 200
    run_id = start.json()["id"]

    pause = client.post(f"/api/runs/{run_id}/pause")
    assert pause.status_code == 200
    assert pause.json()["status"] == "paused"

    resume = client.post(f"/api/runs/{run_id}/resume")
    assert resume.status_code == 200
    assert resume.json()["status"] == "running"

    cancel = client.post(f"/api/runs/{run_id}/cancel")
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"


def test_websocket_live_run_control(client, fake_runner_env):
    with client.websocket_connect("/ws/simulation") as websocket:
        websocket.send_json({
            "cmd": "start",
            "scenario": "S0_CMR_baseline",
            "band": "central",
            "dt": 0.1,
        })

        started = websocket.receive_json()
        assert started["type"] == "started"

        step = websocket.receive_json()
        assert step["type"] == "step"

        websocket.send_json({"cmd": "pause"})
        paused = websocket.receive_json()
        assert paused["type"] == "paused"

        websocket.send_json({"cmd": "resume"})
        resumed = websocket.receive_json()
        assert resumed["type"] == "resumed"

        websocket.send_json({"cmd": "cancel"})
        cancelled = websocket.receive_json()
        assert cancelled["type"] == "cancelled"
