"""Reproducible experiments.

    python -m experiments.run                                  # full, takes a while
    python -m experiments.run --config experiments/configs/quick.json --out data/quick
"""

import argparse
import csv
import itertools
import json
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from nexus.analyze import graph_scores, overlap, rank
from nexus.generate import generate_city
from nexus.optimize import (HOURS, cost, exhaustive, greedy, local_search, outage,
                            random_plan, upgraded, useful)
from nexus.simulate import final_status, simulate

METHODS = ["no upgrades", "random", "random useful", "greedy", "local search",
           "exhaustive"]
METRICS = ["outage", "affected", "services_pct", "spend"]


def evaluate(city, plan, margin, failures) -> dict:
    """Average the outcome of a plan over a list of failure scenarios."""
    new, capacity = upgraded(city, plan, margin)
    services = [n for n, node in city.nodes.items() if node.sector == "service"]
    hours, affected, retained = [], [], []
    for initial in failures:
        events = simulate(new, list(initial), margin, HOURS, capacity)
        status = final_status(events)
        hit = {a for a, s in status.items()
               if s in ("failed", "degraded") and a not in initial}
        others = [s for s in services if s not in initial]
        hours.append(outage(events))
        affected.append(len(hit))
        retained.append(100 * sum(s not in hit for s in others) / max(len(others), 1))
    return {"outage": statistics.mean(hours), "affected": statistics.mean(affected),
            "services_pct": statistics.mean(retained), "spend": cost(plan)}


def average(results: list[dict]) -> dict:
    return {m: statistics.mean(r[m] for r in results) for m in METRICS}


def compare_one_seed(seed, setup, margin, trials) -> list[dict]:
    city = generate_city(seed, **setup["generator"])
    singles = [(a,) for a in city.nodes]
    doubles = list(itertools.combinations(city.nodes, 2))  # never optimised on
    good = useful(city, margin)
    rows = []
    for budget in setup["budgets"]:
        rng = random.Random(seed)
        plans = {
            "no upgrades": [[]],
            "random": [random_plan(city, budget, rng) for _ in range(trials)],
            "random useful": [random_plan(city, budget, rng, good)
                              for _ in range(trials)],
            "greedy": [greedy(city, budget, margin)],
            "local search": [local_search(city, budget, margin)],
        }
        if setup["exhaustive"]:
            plans["exhaustive"] = [exhaustive(city, budget, margin)]
        for test, failures in (("single", singles), ("double", doubles)):
            for method, chosen in plans.items():
                result = average([evaluate(city, p, margin, failures) for p in chosen])
                rows.append({"network": setup["network"], "seed": seed,
                             "budget": budget, "test": test, "method": method,
                             **result})
    return rows


def sensitivity_one_seed(seed, config) -> list[dict]:
    rows = []
    for factor, values in config["sensitivity"].items():
        for value in values:
            margin, settings = config["margin"], {}
            if factor == "spare capacity":
                margin = value
            elif factor.startswith("redundancy"):
                settings = {"redundancy": value}
                if factor == "redundancy at 150% spare":
                    margin = 1.5
            elif factor == "size":
                settings = config["sizes"][value]
            city = generate_city(seed, **settings)
            if factor == "backup multiplier":
                for node in city.nodes.values():
                    node.backup_hours = round(node.backup_hours * value)
            result = evaluate(city, [], margin, [(a,) for a in city.nodes])
            lost = 100 * result["outage"] / (HOURS * (len(city.nodes) - 1))
            rows.append({"factor": factor, "value": value, "seed": seed,
                         "asset_hours_lost_pct": lost})
    return rows


def graph_one_seed(seed, margin) -> list[dict]:
    city = generate_city(seed)
    ranked = rank(city, margin)
    return [{"seed": seed, "measure": name, "matches_in_top_5": overlap(ranked, s, 5)}
            for name, s in graph_scores(city).items()]


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: round(v, 4) if isinstance(v, float) else v
                          for k, v in row.items()} for row in rows)


def cut(rows, network, budget, test, method) -> list[float]:
    """Per seed: percentage reduction in outage against no upgrades."""
    def pick(name):
        return {r["seed"]: r["outage"] for r in rows
                if (r["network"], r["budget"], r["test"], r["method"])
                == (network, budget, test, name)}
    base, chosen = pick("no upgrades"), pick(method)
    return [100 * (base[s] - chosen[s]) / base[s] if base[s] else 0.0 for s in chosen]


def summarise(config, rows, sensitivity, graph) -> str:
    lines = ["# Experiment results", "",
             f"{config['seeds']} generated networks per setting. Synthetic data; "
             "costs are illustrative.", "",
             "Plans are optimised on single failures. Double failures are never "
             "used for optimising.", "", "## Optimisation methods"]
    for setup in config["comparisons"]:
        for budget in setup["budgets"]:
            key = setup["network"], budget
            lines += ["", f"### {setup['network']} network, budget {budget}", "",
                      "| Method | Outage cut, single | Outage cut, double | "
                      "Assets affected | Services retained | Spend |",
                      "| --- | --- | --- | --- | --- | --- |"]
            for method in METHODS[1:]:
                mine = [r for r in rows if (r["network"], r["budget"], r["test"],
                                            r["method"]) == (*key, "single", method)]
                if not mine:
                    continue
                m = average(mine)
                lines.append(
                    f"| {method} | {statistics.mean(cut(rows, *key, 'single', method)):.1f}% "
                    f"| {statistics.mean(cut(rows, *key, 'double', method)):.1f}% "
                    f"| {m['affected']:.2f} | {m['services_pct']:.1f}% | {m['spend']:.1f} |")
            if setup["exhaustive"]:
                lines.append("")
                best = cut(rows, *key, "single", "exhaustive")
                for method in ("greedy", "local search"):
                    gaps = [b - g for b, g in zip(best, cut(rows, *key, "single", method))]
                    lines.append(
                        f"- {method} found the best plan in "
                        f"{sum(g < 1e-6 for g in gaps)} of {len(gaps)} networks; mean gap "
                        f"{statistics.mean(gaps):.1f} points, largest {max(gaps):.1f}.")
    if graph:
        lines += ["", "## Graph measures against simulation (default size)", "",
                  "| Measure | Matches in the simulated top 5, average |", "| --- | --- |"]
        for name in sorted({r["measure"] for r in graph}):
            values = [r["matches_in_top_5"] for r in graph if r["measure"] == name]
            lines.append(f"| {name} | {statistics.mean(values):.1f} of 5 |")
    lines += ["", "## Sensitivity (no upgrades, single failures)", "",
              "| Factor | Value | Asset-hours lost |", "| --- | --- | --- |"]
    for factor, value, mean in sensitivity_means(config, sensitivity):
        lines.append(f"| {factor} | {value} | {mean:.1f}% |")
    return "\n".join(lines) + "\n"


def sensitivity_means(config, rows):
    for factor, values in config["sensitivity"].items():
        for value in values:
            yield factor, value, statistics.mean(
                r["asset_hours_lost_pct"] for r in rows
                if r["factor"] == factor and r["value"] == value)


def style(axis, title):
    axis.set_title(title, fontsize=10, loc="left")
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(labelsize=8)


def charts(config, rows, sensitivity, out: Path) -> None:
    panels = [(s["network"], b) for s in config["comparisons"] for b in s["budgets"]]
    fig, axes = plt.subplots(len(panels), 1, figsize=(7, 2.4 * len(panels)),
                             squeeze=False, sharex=True)
    for axis, (network, budget) in zip(axes[:, 0], panels):
        present = {r["method"] for r in rows
                   if (r["network"], r["budget"]) == (network, budget)}
        methods = [m for m in METHODS[1:] if m in present]
        values = [statistics.mean(cut(rows, network, budget, "single", m))
                  for m in methods]
        bars = axis.barh(methods, values, color="#2a78d6", height=0.6)
        axis.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=8)
        axis.invert_yaxis()
        axis.margins(x=0.12)
        style(axis, f"{network} network, budget {budget}: outage cut (%)")
    fig.tight_layout()
    fig.savefig(out / "optimisers.png", dpi=130)
    plt.close(fig)

    factors = list(config["sensitivity"])
    height = (len(factors) + 2) // 3
    fig, axes = plt.subplots(height, 3, figsize=(10, 3 * height),
                             squeeze=False, sharey=True)
    means = list(sensitivity_means(config, sensitivity))
    for axis in axes.flat[len(factors):]:
        axis.set_visible(False)
    for axis, factor in zip(axes.flat, factors):
        labels = [str(v) for f, v, _ in means if f == factor]
        bars = axis.bar(labels, [m for f, _, m in means if f == factor],
                        color="#2a78d6", width=0.6)
        axis.bar_label(bars, fmt="%.0f", padding=2, fontsize=8)
        style(axis, factor)
    for row in axes:
        row[0].set_ylabel("asset-hours lost (%)", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "sensitivity.png", dpi=130)
    plt.close(fig)


def run(config: dict, out: Path, workers: int | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    seeds = range(config["seeds"])
    with ProcessPoolExecutor(workers) as pool:
        rows = []
        for setup in config["comparisons"]:
            print(f"Comparing methods: {setup['network']} network...", flush=True)
            job = partial(compare_one_seed, setup=setup, margin=config["margin"],
                          trials=config["random_trials"])
            rows += sum(pool.map(job, seeds), [])
        print("Sensitivity and graph measures...", flush=True)
        sensitivity = sum(pool.map(partial(sensitivity_one_seed, config=config), seeds), [])
        graph = sum(pool.map(partial(graph_one_seed, margin=config["margin"]), seeds), [])

    write_csv(out / "optimisers.csv", rows)
    write_csv(out / "sensitivity.csv", sensitivity)
    write_csv(out / "graph_measures.csv", graph)
    (out / "summary.md").write_text(summarise(config, rows, sensitivity, graph),
                                    encoding="utf-8", newline="\n")
    charts(config, rows, sensitivity, out)
    print(f"Results saved to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NEXUS experiments")
    parser.add_argument("--config", default="experiments/configs/default.json")
    parser.add_argument("--out", default="experiments/results")
    args = parser.parse_args()
    run(json.loads(Path(args.config).read_text(encoding="utf-8")), Path(args.out))


if __name__ == "__main__":
    main()
