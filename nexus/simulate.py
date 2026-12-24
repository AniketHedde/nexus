"""Cascading failure simulator. Run: python -m nexus.simulate SUB1 [--margin 0.5]

Rules
1. A resource is lost when every supplier of it has failed.
2. Losing power: run on backup for `backup_hours`, then fail.
3. Losing water or data: services (hospital, fire) are degraded,
   all other assets fail.
4. A supplier fails if, for any one resource, load exceeds capacity.
   Power, water and data are never added together.
Failed assets are never repaired.
"""

import argparse
import math
from dataclasses import dataclass

from nexus.model import RESOURCES, City
from nexus.scenario import add_scenario_argument, scenario_from


@dataclass
class Event:
    hour: int
    asset: str
    status: str  # "failed", "backup" or "degraded"
    reason: str


def loads(city: City, failed: set[str]) -> dict[tuple[str, str], float]:
    """Load per (supplier, resource). Each working consumer splits its demand
    for a resource equally between its working suppliers of that resource."""
    working: dict[tuple[str, str], list[str]] = {}
    for e in city.edges:
        if e.supplier not in failed and e.consumer not in failed:
            working.setdefault((e.consumer, e.carries), []).append(e.supplier)

    result = {(n, r): 0.0 for n in city.nodes for r in RESOURCES}
    for (consumer, resource), suppliers in working.items():
        demand = city.nodes[consumer].demand.get(resource, 1.0)
        for supplier in suppliers:
            result[supplier, resource] += demand / len(suppliers)
    return result


def check_margin(margin: float) -> float:
    if not (math.isfinite(margin) and margin >= 0):
        raise ValueError("margin must be a number >= 0")
    return margin


def margin_argument(text: str) -> float:
    """Command-line type for --margin."""
    try:
        return check_margin(float(text))
    except ValueError:
        raise argparse.ArgumentTypeError("margin must be a number >= 0")


def capacities(city: City, margin: float = 0.5) -> dict[tuple[str, str], float]:
    """Capacity per (asset, resource): the value set on the node, otherwise
    normal load plus spare margin. Upgrades add `extra_capacity` on top."""
    check_margin(margin)
    result = {}
    for (node_id, resource), load in loads(city, set()).items():
        node = city.nodes[node_id]
        if resource in node.capacity:
            value = node.capacity[resource] * (1 + node.extra_capacity)
        else:
            value = load * (1 + margin + node.extra_capacity)
        result[node_id, resource] = value
    return result


def simulate(city: City, initial: list[str], margin: float = 0.5,
             hours: int = 24,
             capacity: dict[tuple[str, str], float] | None = None) -> list[Event]:
    """Fail `initial` at hour 0 and return everything that happens."""
    unknown = [a for a in initial if a not in city.nodes]
    if unknown:
        raise ValueError(f"unknown assets: {unknown}")
    check_margin(margin)
    initial = list(dict.fromkeys(initial))  # drop repeats, keep order

    if capacity is None:
        capacity = capacities(city, margin)
        short = [key for key, load in loads(city, set()).items()
                 if load > capacity[key] + 1e-9]
        if short:
            raise ValueError(f"overloaded before any failure: {short}")
    needs: dict[str, dict[str, list[str]]] = {n: {} for n in city.nodes}
    for e in city.edges:
        needs[e.consumer].setdefault(e.carries, []).append(e.supplier)

    failed = set(initial)
    events = [Event(0, a, "failed", "initial failure") for a in initial]
    power_lost: dict[str, int] = {}  # asset -> hour it lost power
    degraded: set[str] = set()

    hour = 0
    while hour <= hours:
        while True:  # spread until nothing else changes this hour
            overloaded = {n for (n, r), load in loads(city, failed).items()
                          if load > capacity[n, r] + 1e-9}
            new: dict[str, str] = {}
            for node_id, node in city.nodes.items():
                if node_id in failed:
                    continue
                lost = {r for r, s in needs[node_id].items() if failed.issuperset(s)}

                if node_id in overloaded:
                    new[node_id] = "overloaded"
                    continue

                if "power" in lost:
                    if node_id not in power_lost:
                        power_lost[node_id] = hour
                        if node.backup_hours:
                            events.append(Event(hour, node_id, "backup",
                                                f"{node.backup_hours}h of backup"))
                    if hour - power_lost[node_id] >= node.backup_hours:
                        new[node_id] = "no power"
                        continue

                other = sorted(lost - {"power"})
                if other:
                    reason = "no " + " or ".join(other)
                    if node.sector != "service":
                        new[node_id] = reason
                    elif node_id not in degraded:
                        degraded.add(node_id)
                        events.append(Event(hour, node_id, "degraded", reason))

            if not new:
                break
            failed.update(new)
            events.extend(Event(hour, n, "failed", r) for n, r in new.items())

        # Only a backup running out can change anything now, so jump to it.
        expiries = [lost_at + city.nodes[n].backup_hours
                    for n, lost_at in power_lost.items() if n not in failed]
        if not expiries:
            break
        hour = max(hour + 1, min(expiries))

    return events


def final_status(events: list[Event]) -> dict[str, str]:
    """Worst status each affected asset reached."""
    rank = {"backup": 1, "degraded": 2, "failed": 3}
    status: dict[str, str] = {}
    for e in events:
        if rank[e.status] > rank.get(status.get(e.asset), 0):
            status[e.asset] = e.status
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate a cascading failure")
    parser.add_argument("assets", nargs="+", help="assets to fail, e.g. SUB1")
    parser.add_argument("--margin", type=margin_argument, default=0.5,
                        help="spare capacity, 0.5 = 50%% (default)")
    add_scenario_argument(parser)
    args = parser.parse_args()

    city = scenario_from(parser, args)
    try:
        events = simulate(city, [a.upper() for a in args.assets], args.margin)
    except ValueError as error:
        parser.error(str(error))

    for e in events:
        print(f"hour {e.hour:>2}  {e.asset:<8} {e.status:<9} {e.reason}")
    status = list(final_status(events).values())
    print(f"\nOf {len(city.nodes)} assets: {status.count('failed')} failed, "
          f"{status.count('degraded')} degraded")


if __name__ == "__main__":
    main()
