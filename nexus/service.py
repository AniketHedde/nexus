"""Plain functions that return JSON-friendly data. The API calls these."""

from dataclasses import asdict

from nexus.analyze import rank
from nexus.generate import generate_city
from nexus.graph import LAYERS
from nexus.optimize import greedy, score
from nexus.simulate import final_status, simulate


def city_data() -> dict:
    city = generate_city()
    return {
        "nodes": [{**asdict(n), "layer": LAYERS[n.kind]} for n in city.nodes.values()],
        "edges": [asdict(e) for e in city.edges],
    }


def run_simulation(assets: list[str], margin: float = 0.5) -> dict:
    events = simulate(generate_city(), [a.upper() for a in assets], margin)
    return {
        "events": [asdict(e) for e in events],
        "status": final_status(events),
    }


def ranking(margin: float = 0.5) -> list[dict]:
    return rank(generate_city(), margin)


def recommend(budget: int = 10, margin: float = 0.5) -> dict:
    city = generate_city()
    plan = greedy(city, budget, margin)
    return {
        "outage_before": score(city, [], margin),
        "outage_after": score(city, plan, margin),
        "upgrades": [{**asdict(u), "cost": u.cost, "text": str(u)} for u in plan],
    }
