"""Web API. Run: python -m uvicorn api.main:app --reload"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from nexus import service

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


class OptimizeRequest(BaseModel):
    budget: int = Field(10, ge=0, le=30)
    margin: float = Field(0.5, ge=0, le=5)


@app.get("/city")
def get_city():
    return service.city_data()


@app.post("/simulate")
def post_simulate(request: SimulationRequest):
    try:
        return service.run_simulation(request.assets, request.margin)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/ranking")
def get_ranking(margin: float = Query(0.5, ge=0, le=5)):
    return service.ranking(margin)


@app.post("/optimize")
def post_optimize(request: OptimizeRequest):
    return service.recommend(request.budget, request.margin)
