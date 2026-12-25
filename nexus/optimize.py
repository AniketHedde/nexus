"""Choose upgrades within a budget. Run: python -m nexus.optimize [--budget 10]

Score = outage: asset-hours lost over 24h, averaged over every single
failure. A degraded asset counts half. Lower is better.
"""

import argparse
import copy
import random
import time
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


def upgraded(city: City, plan: list[Upgrade], margin: float = 0.5):
    """The upgraded city and the capacity of everything in it."""
    new = apply(city, plan)
    before = capacities(city, margin)
    # A new link comes with room for its normal share; nobody loses capacity.
    return new, {n: max(c, before[n]) for n, c in capacities(new, margin).items()}


def score(city: City, plan: list[Upgrade], margin: float = 0.5) -> float:
    new, capacity = upgraded(city, plan, margin)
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


def cost(plan) -> int:
    return sum(u.cost for u in plan)


def greedy(city: City, budget: int, margin: float = 0.5,
           start: list[Upgrade] | None = None,
           options: list[Upgrade] | None = None,
           deadline: float | None = None) -> list[Upgrade]:
    """Repeatedly buy the upgrade with the best improvement per unit cost.

    After `deadline` (time.monotonic) it returns the plan found so far.
    """
    plan = list(start or [])
    remaining = budget - cost(plan)
    current = score(city, plan, margin)
    if options is None:
        options = candidates(city)
    while True:
        best, best_value, best_score = None, 1e-9, current
        for option in options:
            if deadline is not None and time.monotonic() > deadline:
                return plan
            if option in plan or option.cost > remaining:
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
        remaining -= best.cost
        current = best_score


def local_search(city: City, budget: int, margin: float = 0.5) -> list[Upgrade]:
    """Start from the greedy plan, then keep swapping one upgrade for another
    (and filling any money left over) while that improves the score."""
    options = candidates(city)
    plan = greedy(city, budget, margin, options=options)
    best = score(city, plan, margin)

    def better_swap():
        for i in range(len(plan)):
            rest = plan[:i] + plan[i + 1:]
            for option in options:
                if option in plan or cost(rest) + option.cost > budget:
                    continue
                try:
                    trial = greedy(city, budget, margin, rest + [option], options)
                    value = score(city, trial, margin)
                except LoopError:
                    continue
                if value < best - 1e-9:
                    return trial, value
        return None

    while found := better_swap():
        plan, best = found
    return plan


def exhaustive(city: City, budget: int, margin: float = 0.5) -> list[Upgrade]:
    """Try every plan within budget. Only practical for small networks."""
    options = candidates(city)
    best_plan, best = [], score(city, [], margin)

    def extend(first: int, plan: list[Upgrade], remaining: int):
        nonlocal best_plan, best
        for i in range(first, len(options)):
            option = options[i]
            if option.cost > remaining:
                continue
            trial = plan + [option]
            try:
                value = score(city, trial, margin)
            except LoopError:
                continue
            if value < best - 1e-9:
                best_plan, best = trial, value
            extend(i + 1, trial, remaining - option.cost)

    extend(0, [], budget)
    return best_plan


def random_plan(city: City, budget: int, rng: random.Random,
                options: list[Upgrade] | None = None) -> list[Upgrade]:
    options = list(candidates(city) if options is None else options)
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


def useful(city: City, margin: float = 0.5) -> list[Upgrade]:
    """Upgrades that improve the score on their own."""
    base = score(city, [], margin)
    return [u for u in candidates(city) if score(city, [u], margin) < base - 1e-9]


def explain_plan(city: City, plan: list[Upgrade], margin: float = 0.5) -> list[str]:
    """For each upgrade: what changes if it alone is taken out of the plan."""
    def outcomes(chosen):
        new, capacity = upgraded(city, chosen, margin)
        result = {}
        for first in city.nodes:
            events = simulate(new, [first], margin, HOURS, capacity)
            for e in events:
                if e.status == "failed" and e.asset != first:
                    result[first, e.asset] = e.hour
        return result

    full = outcomes(plan)
    texts = []
    for upgrade in plan:
        without = outcomes([u for u in plan if u != upgrade])
        prevented = [key for key in without if key not in full]
        delayed = sum(1 for k in without if k in full and full[k] > without[k])
        added = sum(1 for k in full if k not in without)
        parts = []
        if prevented:
            firsts = [first for first, _ in prevented]
            top = max(sorted(set(firsts)), key=firsts.count)
            parts.append(f"prevents {len(prevented)} failures across all single-"
                         f"asset tests ({firsts.count(top)} when {top} fails)")
        if delayed:
            parts.append(f"delays {delayed}")
        if added:
            parts.append(f"but adds {added}")
        texts.append(", ".join(parts) or "mainly keeps services from being degraded")
    return texts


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
    reasons = explain_plan(city, plan, args.margin)
    for i, upgrade in enumerate(plan, 1):
        after = score(city, plan[:i], args.margin)
        print(f"  {i}. [cost {upgrade.cost}] {upgrade}  -> outage {after:.1f}")
        print(f"       {reasons[i - 1]}")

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
