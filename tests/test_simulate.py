from nexus.generate import generate_city
from nexus.model import City, Node
from nexus.simulate import final_status, simulate


KIND = {"power": "substation", "water": "pump",
        "telecom": "cell_tower", "service": "hospital"}


def make_city(nodes, edges):
    city = City()
    for node_id, sector, backup in nodes:
        city.add_node(Node(node_id, KIND[sector], sector, backup))
    for edge in edges:
        city.connect(*edge)
    return city


def test_hand_worked_example():
    city = make_city(
        [("S1", "power", 0), ("S2", "power", 0), ("P1", "water", 0),
         ("P2", "water", 0), ("T", "telecom", 4), ("H", "service", 8)],
        [("S1", "P1", "power"), ("S1", "T", "power"), ("S1", "H", "power"),
         ("S2", "P2", "power"), ("T", "P2", "data"), ("P1", "H", "water")],
    )
    events = simulate(city, ["S1"])
    happened = {(e.hour, e.asset, e.status) for e in events}
    assert happened == {
        (0, "S1", "failed"),
        (0, "P1", "failed"),
        (0, "T", "backup"),
        (0, "H", "backup"),
        (0, "H", "degraded"),
        (4, "T", "failed"),
        (4, "P2", "failed"),
        (8, "H", "failed"),
    }


def test_second_supplier_overloads_without_spare_capacity():
    city = make_city(
        [("S1", "power", 0), ("S2", "power", 0), ("A", "water", 0),
         ("B", "water", 0)],
        [("S1", "A", "power"), ("S2", "A", "power"),
         ("S2", "B", "power")],
    )
    # S2 goes from 1.5 units to 2.0 units of load.
    assert "S2" in final_status(simulate(city, ["S1"], margin=0.2))
    assert "S2" not in final_status(simulate(city, ["S1"], margin=0.5))


def test_consumer_failing_does_not_fail_supplier():
    city = generate_city()
    assert final_status(simulate(city, ["HOSP1"])) == {"HOSP1": "failed"}
