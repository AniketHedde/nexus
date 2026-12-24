from nexus.generate import generate_city
from nexus.graph import build_graph, downstream, single_points
from nexus.model import City, Node


def tiny_city():
    city = City()
    for node_id in ("SUB1", "SUB2", "PUMP1", "HOSP1"):
        city.add_node(Node(node_id, "substation", "power"))
    city.connect("SUB1", "PUMP1", "power")
    city.connect("SUB1", "HOSP1", "power")
    city.connect("SUB2", "HOSP1", "power")
    city.connect("PUMP1", "HOSP1", "water")
    return city


def test_downstream():
    graph = build_graph(tiny_city())
    assert downstream(graph, "SUB1") == {"PUMP1", "HOSP1"}
    assert downstream(graph, "HOSP1") == set()


def test_single_points_ignore_backed_up_supply():
    # HOSP1 has SUB2 as a second power supply, so only PUMP1 relies on SUB1.
    assert single_points(tiny_city(), "SUB1") == ["PUMP1"]


def test_graph_matches_city():
    city = generate_city()
    graph = build_graph(city)
    assert graph.number_of_nodes() == len(city.nodes)
    assert graph.number_of_edges() == len(city.edges)
