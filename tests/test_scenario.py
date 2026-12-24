import json

import pytest

from nexus.generate import generate_city
from nexus.model import City
from nexus.scenario import list_scenarios, load_named, load_scenario


def test_default_scenario_is_the_original_city():
    assert load_named("default") == generate_city()


def test_shipped_scenarios_have_different_sizes():
    sizes = {s["name"]: s["assets"] for s in list_scenarios()}
    assert sizes["small"] < sizes["default"] < sizes["large"]


def test_no_redundancy_means_one_supplier_each():
    city = load_named("fragile")
    for node_id in city.nodes:
        for resource in ("power", "water", "data"):
            assert len(city.suppliers(node_id, resource)) <= 1


def test_saved_network_loads_as_a_scenario(tmp_path):
    generate_city().save(tmp_path / "mine.json")
    assert load_scenario(str(tmp_path / "mine.json")) == generate_city()


def test_names_cannot_reach_other_folders():
    with pytest.raises(ValueError):
        load_named("../pyproject")


@pytest.mark.parametrize("content", [
    "not json",
    "[]",
    json.dumps({"version": 99, "nodes": [], "edges": []}),
    json.dumps({"nodes": [{"id": "A"}], "edges": []}),
    json.dumps({"nodes": [], "edges": []}),
    json.dumps({"generator": {"colour": "red"}}),
    json.dumps({"generator": {"substations": 0}}),
])
def test_bad_files_are_rejected(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_scenario(str(path))


def test_old_files_without_a_version_still_load(tmp_path):
    path = tmp_path / "old.json"
    generate_city().save(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["version"]
    assert City.from_dict(data) == generate_city()
