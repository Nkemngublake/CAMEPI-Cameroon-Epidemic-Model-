"""
server/ws_handler.py — WebSocket endpoint for live simulation streaming.

Protocol
--------
Client sends JSON commands:
  {"cmd": "start",  "scenario": "S0_CMR_baseline", "band": "central", "dt": 0.1}
  {"cmd": "pause"}
  {"cmd": "resume"}
  {"cmd": "cancel"}

Server sends JSON messages:
  {"type": "step",      "data": { year, progress, prevalence, art_coverage, … }}
  {"type": "paused",    "data": {}}
  {"type": "resumed",   "data": {}}
  {"type": "complete",  "data": { run_id, elapsed }}
  {"type": "error",     "data": { message }}
"""
import asyncio
import json
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from camepi.solver import SimulationRunner
from server.services import merge_runtime_config
from server.state import app_state

router = APIRouter()


@router.websocket("/ws/simulation")
async def ws_simulation(ws: WebSocket):
    await ws.accept()

    runner = None
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_event_loop()
    t0 = None

    def on_step(metrics: dict):
        """Called from the SimulationRunner thread — put into async queue."""
        loop.call_soon_threadsafe(queue.put_nowait, ("step", metrics))

    async def _send(msg_type: str, data: dict | None = None):
        try:
            await ws.send_json({"type": msg_type, "data": data or {}})
        except Exception:
            pass

    try:
        while True:
            # Wait for a command from the client
            try:
                raw = await asyncio.wait_for(ws.receive_text(), timeout=0.05)
                msg = json.loads(raw)
                cmd = msg.get("cmd", "")
            except asyncio.TimeoutError:
                msg = None
                cmd = ""
            except WebSocketDisconnect:
                if runner and runner.status == "running":
                    runner.cancel()
                return

            # ---- Handle commands ----
            if cmd == "start":
                scenarios = app_state.scenarios
                bands = app_state.bands
                sc_key = msg.get("scenario", "S0_CMR_baseline")
                band_key = msg.get("band", "central")
                runtime_config = merge_runtime_config(app_state.config)
                dt = msg.get("dt", runtime_config.get("dt", 0.1))

                if sc_key not in scenarios:
                    await _send("error", {"message": f"Unknown scenario: {sc_key}"})
                    continue
                if band_key not in bands:
                    await _send("error", {"message": f"Unknown band: {band_key}"})
                    continue

                # Cancel any previous runner
                if runner and runner.status in ("running", "paused"):
                    runner.cancel()

                sc = scenarios[sc_key]
                bp = bands[band_key]
                runner = SimulationRunner(
                    sc,
                    bp,
                    dt=dt,
                    on_step=on_step,
                    config=runtime_config,
                )
                app_state.active_runner = runner
                runner.start()
                t0 = time.time()
                await _send("started", {"run_id": runner.id, "scenario": sc_key, "band": band_key})

            elif cmd == "pause" and runner:
                runner.pause()
                await _send("paused")

            elif cmd == "resume" and runner:
                runner.resume()
                await _send("resumed")

            elif cmd == "cancel" and runner:
                runner.cancel()
                await _send("cancelled")
                runner = None

            # ---- Drain the step queue ----
            while not queue.empty():
                msg_type, data = queue.get_nowait()
                await _send(msg_type, data)

            # ---- Check for completion ----
            if runner and runner.status == "completed":
                elapsed = round(time.time() - t0, 2) if t0 else 0
                await _send("complete", {"run_id": runner.id, "elapsed": elapsed})
                runner = None

            elif runner and runner.status == "failed":
                await _send("error", {"message": runner.error or "Unknown error"})
                runner = None

    except WebSocketDisconnect:
        if runner and runner.status in ("running", "paused"):
            runner.cancel()
    except Exception as e:
        try:
            await _send("error", {"message": str(e)})
        except Exception:
            pass
