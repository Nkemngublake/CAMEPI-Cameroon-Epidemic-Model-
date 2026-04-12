"""
server/app.py — FastAPI application with CORS and route registration.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server.routes import config as config_routes
from server.routes import scenarios as scenario_routes
from server.routes import runs as run_routes
from server.routes import sensitivity as sensitivity_routes
from server.routes import montecarlo as mc_routes
from server.routes import calibration as cal_routes
from server.routes import figures as figure_routes
from server.ws_handler import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="CAMEPI — HIV Epidemic Model for Cameroon",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(config_routes.router, prefix="/api")
app.include_router(scenario_routes.router, prefix="/api")
app.include_router(run_routes.router, prefix="/api")
app.include_router(sensitivity_routes.router, prefix="/api")
app.include_router(mc_routes.router, prefix="/api")
app.include_router(cal_routes.router, prefix="/api")
app.include_router(figure_routes.router, prefix="/api")
app.include_router(ws_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
