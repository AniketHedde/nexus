"""Plain functions that return JSON-friendly data. The API calls these."""

import hmac
import os
import threading
import time
from collections import OrderedDict
from dataclasses import asdict

from nexus import scenario_store
from nexus.analyze import rank
from nexus.graph import LAYERS
from nexus.optimize import (COSTS, HOURS, Upgrade, explain_plan, greedy, score,
                            upgraded)
from nexus.scenario import list_scenarios, load_named
from nexus.simulate import final_status, simulate

MAX_UPGRADES = 30
MAX_SAVED_PLANS = 128
MIN_PASSWORD = 12  # shorter edit passwords are ignored
MAX_WRONG_PASSWORDS = 5  # per minute

_plans: OrderedDict = OrderedDict()  # read-only demo: finished searches
_searching = threading.Lock()
_edits = 0  # counts changes to user scenarios
_wrong: list[float] = []  # times of recent wrong passwords
_checking = threading.Lock()


class Busy(Exception):
    pass


class TooManyAttempts(Exception):
    pass


def read_only() -> bool:
    """Public demo mode: no editing, and gentle on a small server."""
    return os.environ.get("NEXUS_READ_ONLY", "").lower() in ("1", "true", "yes")


def edit_password() -> str:
    password = os.environ.get("NEXUS_EDIT_PASSWORD", "")
    return password if len(password) >= MIN_PASSWORD else ""


def may_edit(given: str) -> bool:
    """Anyone may edit a local copy; the public demo needs the password."""
    if not read_only():
        return True
    expected = edit_password()
    if not expected or not given:
        return False
    with _checking:
        now = time.monotonic()
        _wrong[:] = [t for t in _wrong if now - t < 60]
        if len(_wrong) >= MAX_WRONG_PASSWORDS:
            raise TooManyAttempts("too many wrong passwords; wait a minute")
        if hmac.compare_digest(given.encode(), expected.encode()):
            return True
        _wrong.append(now)
        return False


def changed() -> None:
    """A scenario changed, so saved plans may be wrong."""
    global _edits
    _edits += 1
    _plans.clear()


def scenarios() -> list[dict]:
    return list_scenarios()


def scenario_network(name: str) -> dict:
    return scenario_store.network(name)


def create_scenario(name: str, description: str, nodes: list, edges: list) -> dict:
    scenario_store.create(name, description, nodes, edges)
    changed()
    return scenario_store.network(name)


def update_scenario(name: str, description: str, nodes: list, edges: list) -> dict:
    scenario_store.update(name, description, nodes, edges)
    changed()
    return scenario_store.network(name)


def delete_scenario(name: str) -> None:
    scenario_store.delete(name)
    changed()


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
    if not read_only():
        return search(budget, margin, scenario)
    # A finished answer stays right until a scenario is edited.
    key = (budget, margin, scenario)
    if key in _plans:
        return _plans[key]
    if not _searching.acquire(blocking=False):
        raise Busy("another search is running; try again in a minute")
    try:
        edits = _edits
        result = search(budget, margin, scenario)
        if result["complete"] and edits == _edits:
            _plans[key] = result
            if len(_plans) > MAX_SAVED_PLANS:
                _plans.popitem(last=False)
        return result
    finally:
        _searching.release()


def search(budget: int, margin: float, scenario: str) -> dict:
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
