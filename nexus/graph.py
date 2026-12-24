"""Dependency graph. Run: python -m nexus.graph [ASSET_ID]"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to a file, no window needed
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.lines import Line2D

from nexus.model import City
from nexus.scenario import add_scenario_argument, scenario_from

# Row of each asset type in the drawing, top (0) to bottom.
LAYERS = {
    "power_plant": 0,
    "substation": 1,
    "treatment_plant": 2,
    "exchange": 2,
    "cell_tower": 3,
    "pump": 4,
    "hospital": 5,
    "fire_station": 5,
}
SECTOR_COLOURS = {"power": "#f4b942", "water": "#5aa9e6",
                  "telecom": "#b18be0", "service": "#8fd18f"}
EDGE_COLOURS = {"power": "#d98c00", "water": "#1f77b4", "data": "#7b4fb3"}


def build_graph(city: City) -> nx.MultiDiGraph:
    """Arrows point from the supplier to the asset that needs it."""
    graph = nx.MultiDiGraph()
    for node in city.nodes.values():
        graph.add_node(node.id, kind=node.kind, sector=node.sector)
    for edge in city.edges:
        graph.add_edge(edge.supplier, edge.consumer, key=edge.carries)
    return graph


def downstream(graph: nx.MultiDiGraph, asset: str) -> set[str]:
    """Everything that depends on the asset, directly or indirectly.

    These *could* be affected. Backups and second suppliers are
    handled by the simulator (Step 3).
    """
    return nx.descendants(graph, asset)


def single_points(city: City, asset: str) -> list[str]:
    """Assets for which this is the only supplier of something."""
    return sorted({
        e.consumer for e in city.edges
        if e.supplier == asset
        and city.suppliers(e.consumer, e.carries) == [asset]
    })


def draw(graph: nx.MultiDiGraph, path: str, failed: str | None = None) -> None:
    rows: dict[int, list[str]] = {}
    for node, data in graph.nodes(data=True):
        rows.setdefault(LAYERS[data["kind"]], []).append(node)
    positions = {
        node: ((i + 0.5) / len(nodes), -row)
        for row, nodes in rows.items()
        for i, node in enumerate(nodes)
    }
    affected = downstream(graph, failed) if failed else set()

    def colour(node):
        if node == failed:
            return "#d62728"
        if node in affected:
            return "#ff9896"
        if failed:
            return "#dddddd"
        return SECTOR_COLOURS[graph.nodes[node]["sector"]]

    plt.figure(figsize=(16, 10))
    for resource, edge_colour in EDGE_COLOURS.items():
        edges = [(u, v) for u, v, key in graph.edges(keys=True) if key == resource]
        nx.draw_networkx_edges(graph, positions, edgelist=edges,
                               edge_color=edge_colour, alpha=0.45, node_size=1100)
    nx.draw_networkx_nodes(graph, positions, node_size=1100,
                           node_color=[colour(n) for n in graph.nodes])
    nx.draw_networkx_labels(graph, positions, font_size=7)
    plt.legend(handles=[Line2D([], [], color=c, label=r)
                        for r, c in EDGE_COLOURS.items()], loc="upper left")
    plt.title(f"If {failed} fails: red = failed, pink = could be affected"
              if failed else "NEXUS city: arrows point from supplier to consumer")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw the dependency graph")
    parser.add_argument("asset", nargs="?", help="show what depends on this asset")
    add_scenario_argument(parser)
    args = parser.parse_args()

    city = scenario_from(parser, args)
    graph = build_graph(city)
    asset = args.asset.upper() if args.asset else None
    if asset and asset not in graph:
        parser.error(f"unknown asset: {asset}")

    if asset:
        print(f"Depends on {asset}: {sorted(downstream(graph, asset))}")
        print(f"Rely on {asset} alone for something: {single_points(city, asset)}")

    path = f"data/city_{asset}.png" if asset else "data/city.png"
    Path("data").mkdir(exist_ok=True)
    draw(graph, path, asset)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
