"""Choose upgrades within a budget. Run: python -m nexus.optimize [--budget 10]

Score = outage: asset-hours lost over 24h, averaged over every single
failure. A degraded asset counts half. Lower is better.
"""

import argparse
import copy
import random
from dataclasses import dataclass

from nexus.model import City, LoopError
from nexus.simulate import capacities, margin_argument, simulate
from nexus.scenario import add_scenario_argument, scenario_from

HOURS = 24
COSTS = {"link": 3, "backup": 2, "capacity": 2}  # illustrative units
BACKUP_HOURS = 12
EXTRA_CAPACITY = 0.5


@dataclass(frozen=True)
class Upgrade:
    kind: str            # "link", "backup" or "capacity"
    asset: str
    supplier: str = ""
    carries: str = ""

    @property
    def cost(self) -> int:
        return COSTS[self.kind]

    def __str__(self) -> str:
        if self.kind == "link":
            return f"second {self.carries} supply: {self.supplier} -> {self.asset}"
        if self.kind == "backup":
            return f"+{BACKUP_HOURS}h backup power at {self.asset}"
        return f"+{EXTRA_CAPACITY:.0%} capacity at {self.asset}"


def apply(city: City, plan: list[Upgrade]) -> City:
    """Return an upgraded copy; the original is not changed."""
    new = copy.deepcopy(city)
    for u in plan:
        if u.kind == "link":
            new.connect(u.supplier, u.asset, u.carries)
        elif u.kind == "backup":
            new.nodes[u.asset].backup_hours += BACKUP_HOURS
        else:
            new.nodes[u.asset].extra_capacity += EXTRA_CAPACITY
    return new


def outage(events) -> float:
    """Asset-hours lost, not counting the assets failed on purpose."""
    start = {e.asset for e in events if e.reason == "initial failure"}
    weight: dict[str, float] = {}
    total = 0.0
    for e in events:  # events are in time order
        if e.asset in start or e.status == "backup":
            continue
        new_weight = 1.0 if e.status == "failed" else 0.5
        total += (new_weight - weight.get(e.asset, 0.0)) * (HOURS - e.hour)
        weight[e.asset] = new_weight
    return total


def score(city: City, plan: list[Upgrade], margin: float = 0.5) -> float:
    new = apply(city, plan)
    before = capacities(city, margin)
    # A new link comes with room for its normal share; nobody loses capacity.
    capacity = {n: max(c, before[n]) for n, c in capacities(new, margin).items()}
    total = sum(outage(simulate(new, [a], margin, HOURS, capacity))
                for a in city.nodes)
    return total / len(city.nodes)


def candidates(city: City) -> list[Upgrade]:
    options = []
    supplying = {(e.supplier, e.carries) for e in city.edges}
    for node_id, node in city.nodes.items():
        for carries in ("power", "water", "data"):
            current = city.suppliers(node_id, carries)
            if len(current) != 1:
                continue  # not needed, or already backed up
            kind = city.nodes[current[0]].kind
            options += [
                Upgrade("link", node_id, other, carries)
                for other, o in city.nodes.items()
                if other not in (current[0], node_id) and o.kind == kind
                and (other, carries) in supplying
                and not city.depends_on(other, node_id, carries)
            ]
        if city.suppliers(node_id, "power"):
            options.append(Upgrade("backup", node_id))
        if any(e.supplier == node_id for e in city.edges):
            options.append(Upgrade("capacity", node_id))
    return options


def greedy(city: City, budget: int, margin: float = 0.5) -> list[Upgrade]:
    """Repeatedly buy the upgrade with the best improvement per unit cost."""
    plan: list[Upgrade] = []
    current = score(city, plan, margin)
    options = candidates(city)
    while True:
        best, best_value, best_score = None, 1e-9, current
        for option in options:
            if option in plan or option.cost > budget:
                continue
            try:
                new_score = score(city, plan + [option], margin)
            except LoopError:  # clashes with a link already in the plan
                continue
            value = (current - new_score) / option.cost
            if value > best_value:
                best, best_value, best_score = option, value, new_score
        if best is None:
            return plan
        plan.append(best)
        budget -= best.cost
        current = best_score


def random_plan(city: City, budget: int, rng: random.Random) -> list[Upgrade]:
    options = candidates(city)
    rng.shuffle(options)
    plan = []
    for option in options:
        if option.cost <= budget:
            try:
                apply(city, plan + [option])
            except LoopError:
                continue
            plan.append(option)
            budget -= option.cost
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommend upgrades")
    parser.add_argument("--budget", type=int, default=10)
    parser.add_argument("--margin", type=margin_argument, default=0.5)
    parser.add_argument("--trials", type=int, default=200,
                        help="random plans to compare with")
    add_scenario_argument(parser)
    args = parser.parse_args()
    if args.budget < 0 or args.trials < 1:
        parser.error("budget must be >= 0 and trials >= 1")

    city = scenario_from(parser, args)
    base = score(city, [], args.margin)
    print(f"Average outage now: {base:.1f} asset-hours\nSearching...")

    plan = greedy(city, args.budget, args.margin)
    print(f"\nRecommended (budget {args.budget}):")
    for i, upgrade in enumerate(plan, 1):
        after = score(city, plan[:i], args.margin)
        print(f"  {i}. [cost {upgrade.cost}] {upgrade}  -> outage {after:.1f}")

    rng = random.Random(0)
    results = [score(city, random_plan(city, args.budget, rng), args.margin)
               for _ in range(args.trials)]

    def cut(value):
        return (base - value) / base if base else 0.0

    print(f"\nReduction in outage")
    print(f"  recommended plan:        {cut(score(city, plan, args.margin)):.0%}")
    print(f"  random plan (average):   {cut(sum(results) / len(results)):.0%}")
    print(f"  best of {args.trials} random plans: {cut(min(results)):.0%}")


if __name__ == "__main__":
    main()
