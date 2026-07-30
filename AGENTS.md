# AGENTS.md

## Cursor Cloud specific instructions

CAMEPI is a single product (Cameroon HIV epidemic ODE model) with three interfaces:
Python CLI (`camepi/`), a FastAPI + WebSocket backend (`server/`, port 8000), and a
React/Vite web dashboard (`frontend/`, port 5173). There is no database; outputs are
file-based under `results/`.

Standard commands live in the `Makefile` (`make test`, `make lint`, `make server`,
`make frontend`, `make run`, `make check`) and `frontend/package.json`. Prefer those.

Non-obvious notes:

- Python: the VM ships Python 3.12; the README says 3.13+, but everything (tests,
  server, CLI) runs fine on 3.12. There is no hard 3.13 requirement.
- Two dev dependencies are NOT in `requirements.txt` and are installed by the update
  script: `flake8` (needed for `make lint`) and `httpx2` (the installed Starlette's
  `TestClient` requires it, so `tests/test_api.py` fails to import without it).
- Run the web stack in two processes: `make server` (backend, `--reload`, port 8000)
  and `make frontend` (Vite dev, port 5173). Vite proxies `/api` and `/ws` to port 8000.
  Backend health: `GET http://localhost:8000/api/health`.
- The core live simulation is the WebSocket endpoint `ws://localhost:8000/ws/simulation`
  (protocol documented in `server/ws_handler.py`). The frontend is only a visualizer of
  this stream; the backend/CLI are the source of truth for validating model behavior.
- Lint is expected to report pre-existing findings (flake8 unused-imports/style; one
  eslint error + warnings). The linters themselves work — treat findings as pre-existing.

Known pre-existing bugs (NOT environment issues — do not attribute to setup):

- Frontend: `frontend/src/components/EChart.tsx` imports the default export of
  `echarts-for-react/lib/core`, which resolves to a module object (not a component) under
  Vite with `echarts-for-react@3.0.6`. This throws "Element type is invalid" and, with no
  error boundary, white-screens the entire dashboard. Backend + CLI are unaffected.
- CLI: `python -m camepi.cli --scenario S0_CMR_baseline` runs a single scenario but figure
  generation still expects all scenarios, raising `KeyError: ('S1_CMR_worst', 'central')`.
  For a fast core-model check use `python -m camepi.cli --calibrate --quick`; for a full
  run use `python -m camepi.cli` (all scenarios; `--quick` for dt=0.2).
