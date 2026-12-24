"""Rank assets by the damage their failure causes.

Run: python -m nexus.analyze [--margin 0.5] [--top 10]
"""

import argparse
import csv
from collections import Counter
from pathlib import Path

import networkx as nx

from nexus.graph import build_graph, downstream
from nexus.model import City
from nexus.simulate import final_status, margin_argument, simulate
from nexus.scenario import add_scenario_argument, scenario_from


def explain(events) -> str:
    """Short summary of why the damage happens."""
    overloaded = [e.asset for e in events if e.reason == "overloaded"]
    # One reason per asset: the latest, so nothing is counted twice.
    latest = {
        e.asset: e.reason for e in events
        if e.status != "backup" and e.reason not in ("initial failure", "overloaded")
    }
    reasons = Counter(latest.values())
    parts = [f"overloads {', '.join(overloaded)}"] if overloaded else []
    parts += [f"{count} x {reason}" for reason, count in reasons.most_common()]
    return "; ".join(parts) or "no knock-on effect"


def rank(city: City, margin: float = 0.5) -> list[dict]:
    """Fail each asset alone. Damage = others failed + half of others degraded."""
    rows = []
    for asset in city.nodes:
        events = simulate(city, [asset], margin)
        status = final_status(events)
        status.pop(asset)
        counts = Counter(status.values())
        rows.append({
            "asset": asset,
            "failed": counts["failed"],
            "degraded": counts["degraded"],
            "damage": counts["failed"] + 0.5 * counts["degraded"],
            "why": explain(events),
        })
    return sorted(rows, key=lambda r: (-r["damage"], r["asset"]))


def graph_scores(city: City) -> dict[str, dict[str, float]]:
    """Scores from the graph's shape only, with no simulation."""
    graph = build_graph(city)
    simple = nx.DiGraph(graph)
    return {
        "direct consumers": dict(simple.out_degree()),
        "downstream count": {n: len(downstream(graph, n)) for n in graph},
        "betweenness": nx.betweenness_centrality(simple),
    }


def overlap(rows: list[dict], scores: dict[str, float], top: int) -> int:
    """How many of the simulator's top assets a graph score also picks."""
    simulated = {r["asset"] for r in rows[:top]}
    guessed = sorted(scores, key=lambda n: (-scores[n], n))[:top]
    return len(simulated & set(guessed))


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank critical assets")
    parser.add_argument("--margin", type=margin_argument, default=0.5)
    parser.add_argument("--top", type=int, default=10)
    add_scenario_argument(parser)
    args = parser.parse_args()

    city = scenario_from(parser, args)
    rows = rank(city, args.margin)
    top = min(args.top, len(rows))

    print(f"{'#':>2}  {'asset':<8} {'damage':>6}  why")
    for i, r in enumerate(rows[:top], 1):
        print(f"{i:>2}  {r['asset']:<8} {r['damage']:>6}  {r['why']}")

    print(f"\nGraph-only scores: matches with the simulated top {top}")
    for name, scores in graph_scores(city).items():
        print(f"  {name:<17} {overlap(rows, scores, top)} of {top}")

    path = Path("data/criticality.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nFull ranking saved to {path}")


if __name__ == "__main__":
    main()
