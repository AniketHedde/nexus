"""Plain functions that return JSON-friendly data. The API calls these."""

import os
import time
from dataclasses import asdict

from nexus import scenario_store
from nexus.analyze import rank
from nexus.graph import LAYERS
from nexus.optimize import (COSTS, HOURS, Upgrade, explain_plan, greedy, score,
                            upgraded)
from nexus.scenario import list_scenarios, load_named
from nexus.simulate import final_status, simulate

MAX_UPGRADES = 30


def scenarios() -> list[dict]:
    return list_scenarios()


def scenario_network(name: str) -> dict:
    return scenario_store.network(name)


def create_scenario(name: str, description: str, nodes: list, edges: list) -> dict:
    scenario_store.create(name, description, nodes, edges)
    return scenario_store.network(name)


def update_scenario(name: str, description: str, nodes: list, edges: list) -> dict:
    scenario_store.update(name, description, nodes, edges)
    return scenario_store.network(name)


def delete_scenario(name: str) -> None:
    scenario_store.delete(name)


def city_data(scenario: str = "default") -> dict:
    city = load_named(scenario)
    return {
        "nodes": [{**asdict(n), "layer": LAYERS[n.kind]} for n in city.nodes.values()],
        "edges": [asdict(e) for e in city.edges],
    }


def to_upgrades(city, items: list[dict]) -> list[Upgrade]:
    if len(items) > MAX_UPGRADES:
        raise ValueError(f"at most {MAX_UPGRADES} upgrades")
    plan = []
    for item in items:
        upgrade = Upgrade(item.get("kind", ""), item.get("asset", ""),
                          item.get("supplier", ""), item.get("carries", ""))
        if upgrade.kind not in COSTS or upgrade.asset not in city.nodes:
            raise ValueError(f"bad upgrade: {item}")
        plan.append(upgrade)
    return plan


def run_simulation(assets: list[str], margin: float = 0.5,
                   scenario: str = "default",
                   upgrades: list[dict] | None = None) -> dict:
    city = load_named(scenario)
    # Ids in hand-made files may not be upper case.
    ids = {n.upper(): n for n in city.nodes}
    initial = [ids.get(a.upper(), a) for a in assets]
    capacity = None
    if upgrades:
        city, capacity = upgraded(city, to_upgrades(city, upgrades), margin)
    events = simulate(city, initial, margin, HOURS, capacity)
    return {
        "events": [asdict(e) for e in events],
        "status": final_status(events),
    }


def ranking(margin: float = 0.5, scenario: str = "default") -> list[dict]:
    return rank(load_named(scenario), margin)


def recommend(budget: int = 10, margin: float = 0.5,
              scenario: str = "default") -> dict:
    city = load_named(scenario)
    limit = float(os.environ.get("NEXUS_OPTIMIZE_SECONDS", "120"))
    deadline = time.monotonic() + limit
    plan = greedy(city, budget, margin, deadline=deadline)
    return {
        "complete": time.monotonic() <= deadline,
        "outage_before": score(city, [], margin),
        "outage_after": score(city, plan, margin),
        "upgrades": [
            {**asdict(u), "cost": u.cost, "text": str(u), "why": why}
            for u, why in zip(plan, explain_plan(city, plan, margin))
        ],
    }
