"""Plain functions that return JSON-friendly data. The API calls these."""

from dataclasses import asdict

from nexus.analyze import rank
from nexus.graph import LAYERS
from nexus.optimize import explain_plan, greedy, score
from nexus.scenario import list_scenarios, load_named
from nexus.simulate import final_status, simulate


def scenarios() -> list[dict]:
    return list_scenarios()


def city_data(scenario: str = "default") -> dict:
    city = load_named(scenario)
    return {
        "nodes": [{**asdict(n), "layer": LAYERS[n.kind]} for n in city.nodes.values()],
        "edges": [asdict(e) for e in city.edges],
    }


def run_simulation(assets: list[str], margin: float = 0.5,
                   scenario: str = "default") -> dict:
    city = load_named(scenario)
    # Ids in hand-made files may not be upper case.
    ids = {n.upper(): n for n in city.nodes}
    events = simulate(city, [ids.get(a.upper(), a) for a in assets], margin)
    return {
        "events": [asdict(e) for e in events],
        "status": final_status(events),
    }


def ranking(margin: float = 0.5, scenario: str = "default") -> list[dict]:
    return rank(load_named(scenario), margin)


def recommend(budget: int = 10, margin: float = 0.5,
              scenario: str = "default") -> dict:
    city = load_named(scenario)
    plan = greedy(city, budget, margin)
    return {
        "outage_before": score(city, [], margin),
        "outage_after": score(city, plan, margin),
        "upgrades": [
            {**asdict(u), "cost": u.cost, "text": str(u), "why": why}
            for u, why in zip(plan, explain_plan(city, plan, margin))
        ],
    }
