import networkx as nx

import nexus


def test_package_imports():
    assert nexus.__version__ == "0.1.0"


def test_first_dependency():
    # An edge points from the supplier to the asset that needs it.
    graph = nx.DiGraph()
    graph.add_edge("substation", "water_pump", carries="power")
    graph.add_edge("water_pump", "hospital", carries="water")

    assert nx.descendants(graph, "substation") == {"water_pump", "hospital"}
