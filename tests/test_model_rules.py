import pytest

from nexus.benchmark import grid_to_city
from nexus.model import City, LoopError, Node
from nexus.optimize import apply, candidates
from nexus.simulate import final_status, simulate


def mixed_city(**b_settings):
    """B supplies power to C (shared with A) and water to D."""
    city = City()
    city.add_node(Node("A", "substation", "power"))
    city.add_node(Node("B", "substation", "power", **b_settings))
    city.add_node(Node("C", "pump", "water"))
    city.add_node(Node("D", "hospital", "service"))
    city.connect("A", "C", "power")
    city.connect("B", "C", "power")
    city.connect("B", "D", "water")
    return city


def test_water_load_does_not_hide_a_power_overload():
    # B's power load doubles (0.5 -> 1.0) with capacity 0.75.
    # Added to its water load it would only rise from 1.5 to 2.0.
    assert "B" in final_status(simulate(mixed_city(), ["A"], margin=0.5))


def test_explicit_capacity_is_used():
    city = mixed_city(capacity={"power": 1.0})
    assert "B" not in final_status(simulate(city, ["A"], margin=0))


def test_capacity_below_normal_load_rejected():
    with pytest.raises(ValueError):
        simulate(mixed_city(capacity={"power": 0.1}), ["A"])


def test_bad_demand_rejected():
    for bad in ({"steam": 1.0}, {"power": -1.0}):
        with pytest.raises(ValueError):
            Node("N", "pump", "water", demand=bad)


@pytest.mark.parametrize("backup, fails_at", [(24, 24), (25, None)])
def test_backup_at_end_of_window(backup, fails_at):
    city = City()
    city.add_node(Node("S", "substation", "power"))
    city.add_node(Node("H", "hospital", "service", backup))
    city.connect("S", "H", "power")
    hours = [e.hour for e in simulate(city, ["S"])
             if e.asset == "H" and e.status == "failed"]
    assert hours == ([] if fails_at is None else [fails_at])


def test_loop_within_one_resource_rejected():
    city = mixed_city()
    city.connect("C", "A", "data")   # a different resource is fine
    city.connect("A", "B", "power")
    with pytest.raises(LoopError):
        city.connect("B", "A", "power")


def test_upgrade_links_are_valid_between_same_type_assets():
    # Substations feeding substations, as in the IEEE grids.
    links = [(i, i // 2) for i in range(1, 14)] + [(3, 4), (5, 9), (7, 10)]
    city = grid_to_city(list(range(14)), links, {0}, set(range(5, 14)))
    options = [u for u in candidates(city) if u.kind == "link"]
    assert options
    for option in options:
        apply(city, [option])  # raises on a self-link or a loop


def test_simultaneous_failures_remove_redundancy():
    # C survives losing either supplier, but not both.
    for one in ("A", "B"):
        assert "C" not in final_status(simulate(mixed_city(), [one], margin=2))
    assert "C" in final_status(simulate(mixed_city(), ["A", "B"], margin=2))
