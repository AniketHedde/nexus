import pytest

from nexus.benchmark import grid_to_city, load_case


def test_power_flows_away_from_the_source():
    # Square grid 0-1-3-2-0 with the source at bus 0.
    city = grid_to_city([0, 1, 2, 3], [(0, 1), (0, 2), (1, 3), (2, 3)],
                        sources={0}, load_buses={1, 2, 3})
    assert city.suppliers("BUS0", "power") == []
    assert city.suppliers("BUS1", "power") == ["BUS0"]
    assert city.suppliers("BUS3", "power") == ["BUS1", "BUS2"]


def test_cut_off_bus_is_rejected():
    with pytest.raises(ValueError):
        grid_to_city([0, 1], [], sources={0}, load_buses={1})


def test_ieee_39_bus():
    pytest.importorskip("pandapower")
    city = load_case("case39")
    assert sum(n.id.startswith("BUS") for n in city.nodes.values()) == 39
