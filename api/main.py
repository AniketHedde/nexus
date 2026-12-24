"""Web API. Run: python -m uvicorn api.main:app --reload"""

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from nexus import service
from nexus.scenario import UnknownScenario

app = FastAPI(title="NEXUS API", version="0.1.0")

# Lets the React dev server (Step 7) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class SimulationRequest(BaseModel):
    assets: list[str] = Field(min_length=1, examples=[["SUB3"]])
    margin: float = Field(0.5, ge=0, le=5)
    scenario: str = "default"


class OptimizeRequest(BaseModel):
    budget: int = Field(10, ge=0, le=30)
    margin: float = Field(0.5, ge=0, le=5)
    scenario: str = "default"


@app.exception_handler(UnknownScenario)
def unknown_scenario(request: Request, error: UnknownScenario):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(ValueError)
def bad_input(request: Request, error: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(error)})


@app.get("/scenarios")
def get_scenarios():
    return service.scenarios()


@app.get("/city")
def get_city(scenario: str = "default"):
    return service.city_data(scenario)


@app.post("/simulate")
def post_simulate(request: SimulationRequest):
    return service.run_simulation(request.assets, request.margin, request.scenario)


@app.get("/ranking")
def get_ranking(margin: float = Query(0.5, ge=0, le=5), scenario: str = "default"):
    return service.ranking(margin, scenario)


@app.post("/optimize")
def post_optimize(request: OptimizeRequest):
    return service.recommend(request.budget, request.margin, request.scenario)
