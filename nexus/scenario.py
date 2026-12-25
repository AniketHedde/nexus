"""Named scenarios in the `scenarios/` folder.

A scenario file holds either generator settings or a complete network:
    {"version": 1, "description": "...", "generator": {"substations": 12}}
    {"version": 1, "description": "...", "nodes": [...], "edges": [...]}
"""

import argparse
import json
import os
from pathlib import Path

from nexus.generate import generate_city
from nexus.model import FORMAT_VERSION, City

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "scenarios"  # built in, read-only
USER_FOLDER = Path(os.environ.get("NEXUS_DATA", ROOT / "data")) / "scenarios"


class UnknownScenario(ValueError):
    pass


def read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))  # Notepad adds a BOM
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read {path.name}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return data


def build(data: dict) -> City:
    if data.get("version", FORMAT_VERSION) != FORMAT_VERSION:
        raise ValueError(f"unsupported file version: {data['version']}")
    if "generator" not in data:
        return City.from_dict(data)
    try:
        return generate_city(**data["generator"])
    except TypeError as error:
        raise ValueError(f"bad generator settings: {error}") from error


def names() -> list[str]:
    return sorted({p.stem for folder in (FOLDER, USER_FOLDER)
                   for p in folder.glob("*.json")})


def path_of(name: str) -> Path:
    built_in = FOLDER / f"{name}.json"
    return built_in if built_in.is_file() else USER_FOLDER / f"{name}.json"


def is_editable(name: str) -> bool:
    return path_of(name).parent == USER_FOLDER


def load_named(name: str) -> City:
    """Load by name only. Safe for names that come from the web."""
    if name not in names():
        raise UnknownScenario(f"unknown scenario {name!r}; choose from {names()}")
    return build(read(path_of(name)))


def load_scenario(name_or_path: str) -> City:
    """Load by name, or from any file (command line only)."""
    if name_or_path.endswith(".json"):
        return build(read(Path(name_or_path)))
    return load_named(name_or_path)


def list_scenarios() -> list[dict]:
    result = []
    for name in names():
        try:
            data = read(path_of(name))
            city = build(data)
        except ValueError:
            continue  # one broken file should not hide the others
        result.append({"name": name, "description": data.get("description", ""),
                       "editable": is_editable(name),
                       "assets": len(city.nodes), "dependencies": len(city.edges)})
    return result


def add_scenario_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--scenario", default="default",
                        help="a name from scenarios/ or a .json file")


def scenario_from(parser: argparse.ArgumentParser, args: argparse.Namespace) -> City:
    try:
        return load_scenario(args.scenario)
    except ValueError as error:
        parser.error(str(error))
