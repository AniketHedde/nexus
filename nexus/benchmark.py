"""Run NEXUS on IEEE test grids. Run: python -m nexus.benchmark case39

The power grid comes from pandapower. Water, telecom and services are
synthetic. Electrical values (MW, impedance, voltage) are NOT used: only
which buses are connected.
"""

import argparse
import random

from nexus.analyze import rank
from nexus.generate import add_services
from nexus.model import City, Node
from nexus.simulate import margin_argument

CASES = ["case14", "case30", "case39", "case118"]


def grid_to_city(buses, links, sources, load_buses, seed: int = 42) -> City:
    """Turn an undirected grid into a supplier -> consumer network.

    Power is assumed to flow away from the nearest source: a bus is supplied
    by each neighbour that is one step closer to a source than it is.
    """
    neighbours = {b: set() for b in buses}
    for a, b in links:
        if a != b:
            neighbours[a].add(b)
            neighbours[b].add(a)

    distance = {s: 0 for s in sources}
    frontier = list(distance)
    while frontier:
        following = []
        for bus in frontier:
            for other in neighbours[bus]:
                if other not in distance:
                    distance[other] = distance[bus] + 1
                    following.append(other)
        frontier = following

    cut_off = [b for b in buses if b not in distance]
    if cut_off:
        raise ValueError(f"buses not connected to any source: {cut_off}")

    city = City()
    for bus in buses:
        kind = "power_plant" if bus in sources else "substation"
        city.add_node(Node(f"BUS{bus}", kind, "power"))
    for bus in buses:
        for other in sorted(neighbours[bus]):
            if distance[other] == distance[bus] - 1:
                city.connect(f"BUS{other}", f"BUS{bus}", "power")

    subs = [f"BUS{b}" for b in sorted(load_buses) if b not in sources]
    if not subs:
        raise ValueError("no load buses to power the city services")
    add_services(city, subs, random.Random(seed), scale=max(1, round(len(subs) / 6)))
    return city


def load_case(name: str, seed: int = 42) -> City:
    try:
        import pandapower.networks as networks
    except ImportError:
        raise SystemExit('pandapower is missing: python -m pip install -e ".[dev,grid]"')

    net = getattr(networks, name)()

    def ints(column):
        return [int(v) for v in column]

    links = list(zip(ints(net.line.from_bus), ints(net.line.to_bus)))
    links += list(zip(ints(net.trafo.hv_bus), ints(net.trafo.lv_bus)))
    # Generators with no output only support voltage, so they are not sources.
    sources = set(ints(net.ext_grid.bus)) | set(ints(net.gen[net.gen.p_mw > 0].bus))
    return grid_to_city(ints(net.bus.index), links, sources,
                        set(ints(net.load.bus)), seed)


def main() -> None:
    parser = argparse.ArgumentParser(description="IEEE benchmark grids")
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--margin", type=margin_argument, default=0.5)
    args = parser.parse_args()

    city = load_case(args.case)
    print(f"{args.case}: {len(city.nodes)} assets, {len(city.edges)} dependencies")
    print("Ranking every asset...\n")
    print(f"{'#':>2}  {'asset':<8} {'damage':>6}  why")
    for i, r in enumerate(rank(city, args.margin)[:10], 1):
        print(f"{i:>2}  {r['asset']:<8} {r['damage']:>6}  {r['why']}")


if __name__ == "__main__":
    main()
