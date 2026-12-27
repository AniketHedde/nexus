"""Web API. Run: python -m uvicorn api.main:app --reload

Settings (environment variables):
    NEXUS_CORS_ORIGINS      comma-separated, default http://localhost:5173
    NEXUS_DATA              where user scenarios are saved, default ./data
    NEXUS_OPTIMIZE_SECONDS  time limit for upgrade search, default 120
    NEXUS_READ_ONLY         1 = public demo: no editing, one search at a time
    NEXUS_EDIT_PASSWORD     lets the owner edit the demo (12+ characters)
"""

import os
from pathlib import Path

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from nexus import service
from nexus.scenario import UnknownScenario
from nexus.scenario_store import ReadOnlyScenario, ScenarioExists

app = FastAPI(title="NEXUS API", version="0.2.0")

# Lets the React dev server call this API from the browser.
origins = os.environ.get("NEXUS_CORS_ORIGINS", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins.split(",") if o.strip()],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


class Network(BaseModel):
    description: str = Field("", max_length=200)
    nodes: list[dict]
    edges: list[dict]


class NewScenario(Network):
    name: str


class SimulationRequest(BaseModel):
    assets: list[str] = Field(min_length=1, max_length=200, examples=[["SUB3"]])
    margin: float = Field(0.5, ge=0, le=5)
    scenario: str = "default"
    upgrades: list[dict] = Field(default_factory=list)


class OptimizeRequest(BaseModel):
    budget: int = Field(10, ge=0, le=30)
    margin: float = Field(0.5, ge=0, le=5)
    scenario: str = "default"


# Every error answers with {"detail": "..."}.
def error_handler(status: int):
    def handle(request: Request, error: Exception):
        return JSONResponse(status_code=status, content={"detail": str(error)})
    return handle


for kind, status in ((UnknownScenario, 404), (ScenarioExists, 409),
                     (ReadOnlyScenario, 403), (service.Busy, 503),
                     (service.TooManyAttempts, 429),
                     (ValueError, 400)):
    app.add_exception_handler(kind, error_handler(status))


def writable(request: Request) -> None:
    given = request.headers.get("x-edit-password", "")
    if not service.may_edit(given):
        raise ReadOnlyScenario("wrong password" if given else "this is a read-only demo")


@app.get("/config")
def get_config():
    return {"read_only": service.read_only(),
            "can_unlock": service.read_only() and bool(service.edit_password())}


@app.post("/unlock", dependencies=[Depends(writable)])
def post_unlock():
    """Lets the dashboard check a password before showing the editor."""
    return {"ok": True}


@app.get("/scenarios")
def get_scenarios():
    return service.scenarios()


@app.get("/scenarios/{name}")
def get_scenario(name: str):
    return service.scenario_network(name)


@app.post("/scenarios", status_code=201, dependencies=[Depends(writable)])
def post_scenario(request: NewScenario):
    return service.create_scenario(request.name, request.description,
                                   request.nodes, request.edges)


@app.put("/scenarios/{name}", dependencies=[Depends(writable)])
def put_scenario(name: str, request: Network):
    return service.update_scenario(name, request.description,
                                   request.nodes, request.edges)


@app.delete("/scenarios/{name}", status_code=204,
            dependencies=[Depends(writable)])
def delete_scenario(name: str):
    service.delete_scenario(name)
    return Response(status_code=204)


@app.get("/city")
def get_city(scenario: str = "default"):
    return service.city_data(scenario)


@app.post("/simulate")
def post_simulate(request: SimulationRequest):
    return service.run_simulation(request.assets, request.margin,
                                  request.scenario, request.upgrades)


@app.get("/ranking")
def get_ranking(margin: float = Query(0.5, ge=0, le=5), scenario: str = "default"):
    return service.ranking(margin, scenario)


@app.post("/optimize")
def post_optimize(request: OptimizeRequest):
    return service.recommend(request.budget, request.margin, request.scenario)


# Serve the built dashboard, if there is one (used by Docker). Keep this last.
dist = Path(__file__).resolve().parents[1] / "dashboard" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
