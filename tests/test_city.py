import pytest

from nexus.generate import generate_city
from nexus.model import City


def test_same_seed_same_city():
    assert generate_city(7) == generate_city(7)


def test_services_have_all_three_resources():
    city = generate_city()
    for node in city.nodes.values():
        if node.sector == "service":
            for resource in ("power", "water", "data"):
                assert city.suppliers(node.id, resource), (node.id, resource)


def test_save_and_load(tmp_path):
    city = generate_city()
    city.save(tmp_path / "city.json")
    assert City.load(tmp_path / "city.json") == city


def test_unknown_node_rejected():
    with pytest.raises(ValueError):
        City().connect("A", "B", "power")
