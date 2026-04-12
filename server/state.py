"""
server/state.py — Application state singleton.

Holds the working CONFIG copy, active runners, and run history.
Thread-safe access via a lock for runner registration.
"""
from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Dict, Optional

from camepi.params import CONFIG
from camepi.scenarios import SCENARIOS, UNCERTAINTY_BANDS


class AppState:
    """Singleton-style application state (instantiated once in app lifespan)."""

    def __init__(self):
        self.config: dict = copy.deepcopy(CONFIG)
        self.scenarios: dict = copy.deepcopy(SCENARIOS)
        self.bands: dict = copy.deepcopy(UNCERTAINTY_BANDS)
        self.runs: Dict[str, dict] = {}       # run_id → RunInfo-like dict
        self.active_runner: Optional[object] = None
        self._lock = threading.Lock()
        self._state_file = Path(self.config["output_root"]) / ".server_state.json"
        self._load()

    def _load(self):
        if not self._state_file.exists():
            return
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8"))
        except Exception:
            return
        self.config.update(data.get("config", {}))
        self.scenarios.update(data.get("scenarios", {}))
        self.bands.update(data.get("bands", {}))
        self.runs.update(data.get("runs", {}))

    def _save_locked(self):
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "config": self.config,
            "scenarios": self.scenarios,
            "bands": self.bands,
            "runs": self.runs,
        }
        self._state_file.write_text(
            json.dumps(payload, indent=2, default=str),
            encoding="utf-8",
        )

    def save(self):
        with self._lock:
            self._save_locked()

    def register_run(self, run_id: str, info: dict):
        with self._lock:
            self.runs[run_id] = info
            self._save_locked()

    def update_run(self, run_id: str, **kwargs):
        with self._lock:
            if run_id in self.runs:
                self.runs[run_id].update(kwargs)
                self._save_locked()

    def get_run(self, run_id: str) -> Optional[dict]:
        return self.runs.get(run_id)

    def list_runs(self) -> list:
        return list(self.runs.values())

    def delete_run(self, run_id: str) -> bool:
        with self._lock:
            removed = self.runs.pop(run_id, None) is not None
            self._save_locked()
            return removed


# Module-level singleton
app_state = AppState()
