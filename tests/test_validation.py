import pytest

from nexus.generate import generate_city
from nexus.model import Node
from nexus.simulate import simulate


def test_repeated_initial_failure_counts_once():
    city = generate_city()
    assert simulate(city, ["SUB1", "SUB1"]) == simulate(city, ["SUB1"])


@pytest.mark.parametrize("margin", [-0.5, float("nan"), float("inf")])
def test_bad_margin_rejected(margin):
    with pytest.raises(ValueError):
        simulate(generate_city(), ["SUB1"], margin)


@pytest.mark.parametrize("kind, sector, backup", [
    ("road", "transport", 0),     # unknown type
    ("pump", "power", 0),         # wrong sector for the type
    ("pump", "water", -3),        # negative backup
    ("pump", "water", 1.5),       # not whole hours
])
def test_bad_node_rejected(kind, sector, backup):
    with pytest.raises(ValueError):
        Node("N", kind, sector, backup)
