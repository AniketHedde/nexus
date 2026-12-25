"""Create, change and delete the user's own scenarios.

Built-in scenarios in `scenarios/` are read-only. User scenarios are saved as
files in `data/scenarios/` (or $NEXUS_DATA/scenarios).
"""

import json
import os
import re

from nexus import scenario
from nexus.model import City

MAX_ASSETS = 200
MAX_DEPENDENCIES = 1000
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
RESERVED = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(10)}


class ScenarioExists(ValueError):
    pass


class ReadOnlyScenario(ValueError):
    pass


def check_name(name: str) -> None:
    if not NAME.fullmatch(name) or name in RESERVED:
        raise ValueError("name: use 1-40 of a-z, 0-9, '-' or '_', starting with a letter or digit")


def network(name: str) -> dict:
    """The full network of any scenario, ready to edit."""
    city = scenario.load_named(name)
    data = scenario.read(scenario.path_of(name))
    return {"name": name, "description": data.get("description", ""),
            "editable": scenario.is_editable(name), **city.to_dict()}


def write(name: str, description: str, nodes: list[dict], edges: list[dict]) -> None:
    if len(nodes) > MAX_ASSETS or len(edges) > MAX_DEPENDENCIES:
        raise ValueError(f"limit is {MAX_ASSETS} assets and {MAX_DEPENDENCIES} dependencies")
    city = City.from_dict({"nodes": nodes, "edges": edges})  # validates
    scenario.USER_FOLDER.mkdir(parents=True, exist_ok=True)
    path = scenario.USER_FOLDER / f"{name}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"description": description, **city.to_dict()}, indent=2),
        encoding="utf-8")
    os.replace(temporary, path)  # never leaves a half-written file


def create(name: str, description: str, nodes: list[dict], edges: list[dict]) -> None:
    check_name(name)
    if name in scenario.names():
        raise ScenarioExists(f"scenario {name!r} already exists")
    write(name, description, nodes, edges)


def require_editable(name: str) -> None:
    scenario.load_named(name)  # raises UnknownScenario
    if not scenario.is_editable(name):
        raise ReadOnlyScenario(f"{name!r} is built in; make a copy to change it")


def update(name: str, description: str, nodes: list[dict], edges: list[dict]) -> None:
    require_editable(name)
    write(name, description, nodes, edges)


def delete(name: str) -> None:
    require_editable(name)
    (scenario.USER_FOLDER / f"{name}.json").unlink()
