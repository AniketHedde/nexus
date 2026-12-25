"""Can a graph neural network predict cascade damage without simulating?

    python -m experiments.surrogate           # full run, several minutes
    python -m experiments.surrogate --quick   # smoke run into data/surrogate

The model is trained on failures in some generated networks and tested on all
failure pairs in networks it never saw, against simpler methods.
NumPy only, so every step of the network and its gradients is visible.
"""

import argparse
import csv
import itertools
import random
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from nexus.generate import generate_city
from nexus.model import KINDS
from nexus.optimize import HOURS
from nexus.simulate import capacities, simulate

RESOURCES = ("power", "water", "data")
FEATURES = len(KINDS) + 2 + len(RESOURCES)
RELATIONS = 2 * len(RESOURCES)
MARGIN = 0.5
TOP = 20


# ---------------------------------------------------------------- data

class Network:
    """A city prepared as arrays: features and one adjacency per relation."""

    def __init__(self, city):
        self.city = city
        self.ids = list(city.nodes)
        self.index = {n: i for i, n in enumerate(self.ids)}
        size = len(self.ids)
        self.base = np.zeros((size, FEATURES))
        kinds = list(KINDS)
        for i, node in enumerate(city.nodes.values()):
            self.base[i, kinds.index(node.kind)] = 1
            self.base[i, len(kinds) + 1] = node.backup_hours / 12
        # adjacency[r] @ h: the average over suppliers (r even) or consumers (r odd)
        self.adjacency = np.zeros((RELATIONS, size, size))
        for e in city.edges:
            r = RESOURCES.index(e.carries)
            s, c = self.index[e.supplier], self.index[e.consumer]
            self.adjacency[2 * r, c, s] = 1
            self.adjacency[2 * r + 1, s, c] = 1
        suppliers = self.adjacency[0::2].sum(axis=2)  # (resource, node)
        self.base[:, len(kinds) + 2:] = suppliers.T / 2
        self.adjacency /= np.maximum(self.adjacency.sum(axis=2, keepdims=True), 1)
        self.capacity = capacities(city, MARGIN)

    def features(self, cases) -> np.ndarray:
        x = np.repeat(self.base[None], len(cases), axis=0)
        for row, case in enumerate(cases):
            for asset in case:
                x[row, self.index[asset], len(KINDS)] = 1
        return x

    def lost(self, case) -> np.ndarray:
        """Fraction of the 24 hours each asset is lost (degraded counts half)."""
        result = np.zeros(len(self.ids))
        weight = {}
        for e in simulate(self.city, list(case), MARGIN, HOURS, self.capacity):
            if e.status == "backup":
                continue
            new = 1.0 if e.status == "failed" else 0.5
            result[self.index[e.asset]] += (new - weight.get(e.asset, 0)) * (HOURS - e.hour) / HOURS
            weight[e.asset] = new
        return result

    def outage(self, lost: np.ndarray, cases) -> np.ndarray:
        """Asset-hours lost per case, not counting the assets failed on purpose."""
        mask = self.features(cases)[:, :, len(KINDS)] == 0
        return HOURS * (lost * mask).sum(axis=1)


def random_network(seed: int, large: bool = False) -> Network:
    rng = random.Random(seed)
    settings = dict(redundancy=rng.uniform(0.5, 2.0))
    if large:
        settings.update(plants=3, substations=rng.randint(10, 14), scale=2)
    else:
        settings.update(substations=rng.randint(5, 8))
    return Network(generate_city(seed, **settings))


def training_data(seeds, cases_per_network: int):
    """(network, features, labels) with single, double and triple failures."""
    data = []
    for seed in seeds:
        network = random_network(seed)
        rng = random.Random(seed)
        cases = [(a,) for a in network.ids]
        while len(cases) < cases_per_network:
            cases.append(tuple(rng.sample(network.ids, rng.choice((2, 2, 3)))))
        labels = np.array([network.lost(c) for c in cases])
        data.append((network, network.features(cases), labels))
    return data


# ---------------------------------------------------------------- model

class GNN:
    """Message passing with separate weights for each resource and direction."""

    def __init__(self, hidden: int = 32, layers: int = 6, seed: int = 0):
        rng = np.random.default_rng(seed)

        def weights(rows, cols):
            return rng.normal(0, np.sqrt(1 / rows), (rows, cols))

        self.layers = layers
        self.p = {"in": weights(FEATURES, hidden), "out": weights(hidden, 1),
                  "bias_out": np.zeros(1)}
        for k in range(layers):
            self.p[f"self{k}"] = weights(hidden, hidden)
            self.p[f"skip{k}"] = weights(FEATURES, hidden)
            self.p[f"bias{k}"] = np.zeros(hidden)
            for r in range(RELATIONS):
                self.p[f"rel{k}_{r}"] = weights(hidden, hidden)

    def forward(self, x, adjacency):
        """x: (cases, assets, features). Returns predictions and a cache."""
        h = np.maximum(x @ self.p["in"], 0)
        cache = [h]
        for k in range(self.layers):
            messages = [a @ h for a in adjacency]
            z = h @ self.p[f"self{k}"] + x @ self.p[f"skip{k}"] + self.p[f"bias{k}"]
            for r, m in enumerate(messages):
                z += m @ self.p[f"rel{k}_{r}"]
            cache.append((h, messages))
            h = np.maximum(z, 0)
            cache.append(h)
        logit = (h @ self.p["out"])[..., 0] + self.p["bias_out"]
        prediction = 1 / (1 + np.exp(-np.clip(logit, -30, 30)))
        return prediction, cache

    def loss_and_gradients(self, x, adjacency, labels):
        """Mean squared error over the assets that were not failed on purpose."""
        prediction, cache = self.forward(x, adjacency)
        mask = x[:, :, len(KINDS)] == 0
        error = (prediction - labels) * mask
        loss = (error ** 2).sum() / mask.sum()

        grads = {}
        d_logit = 2 * error / mask.sum() * prediction * (1 - prediction)
        h = cache[-1]
        grads["out"] = np.einsum("bnh,bn->h", h, d_logit)[:, None]
        grads["bias_out"] = np.array([d_logit.sum()])
        d_h = d_logit[..., None] * self.p["out"][:, 0]
        for k in reversed(range(self.layers)):
            previous, messages = cache[2 * k + 1]
            d_z = d_h * (cache[2 * k + 2] > 0)
            grads[f"self{k}"] = np.einsum("bni,bnj->ij", previous, d_z)
            grads[f"skip{k}"] = np.einsum("bni,bnj->ij", x, d_z)
            grads[f"bias{k}"] = d_z.sum(axis=(0, 1))
            d_h = d_z @ self.p[f"self{k}"].T
            for r, a in enumerate(adjacency):
                grads[f"rel{k}_{r}"] = np.einsum("bni,bnj->ij", messages[r], d_z)
                d_h += a.T @ (d_z @ self.p[f"rel{k}_{r}"].T)
        grads["in"] = np.einsum("bni,bnj->ij", x, d_h * (cache[0] > 0))
        return loss, grads

    def train(self, data, epochs: int, batch: int = 32, rate: float = 4e-3, seed: int = 0):
        rng = np.random.default_rng(seed)
        mean = {k: np.zeros_like(v) for k, v in self.p.items()}
        square = {k: np.zeros_like(v) for k, v in self.p.items()}
        step, history = 0, []
        for epoch in range(epochs):
            batches = []
            for n, (_, x, _) in enumerate(data):
                order = rng.permutation(len(x))
                batches += [(n, order[i:i + batch]) for i in range(0, len(x), batch)]
            rng.shuffle(batches)
            current = rate * (0.1 + 0.9 * (1 + np.cos(np.pi * epoch / epochs)) / 2)
            losses = []
            for n, rows in batches:
                network, x, labels = data[n]
                loss, grads = self.loss_and_gradients(x[rows], network.adjacency, labels[rows])
                losses.append(loss)
                step += 1
                for key, g in grads.items():  # Adam
                    mean[key] = 0.9 * mean[key] + 0.1 * g
                    square[key] = 0.999 * square[key] + 0.001 * g * g
                    self.p[key] -= current * (mean[key] / (1 - 0.9 ** step)) / (
                        np.sqrt(square[key] / (1 - 0.999 ** step)) + 1e-8)
            history.append(float(np.mean(losses)))
        return history

    def predict(self, network: Network, cases, batch: int = 256) -> np.ndarray:
        """Predicted outage in asset-hours for each case."""
        parts = []
        for i in range(0, len(cases), batch):
            chunk = cases[i:i + batch]
            lost, _ = self.forward(network.features(chunk), network.adjacency)
            parts.append(network.outage(lost, chunk))
        return np.concatenate(parts)


# ---------------------------------------------------------------- baselines

def downstream(network: Network) -> dict[str, set[str]]:
    children = {n: [] for n in network.ids}
    for e in network.city.edges:
        children[e.supplier].append(e.consumer)
    result = {}
    for start in network.ids:
        seen, stack = set(), [start]
        while stack:
            for child in children[stack.pop()]:
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        result[start] = seen
    return result


def graph_features(network: Network, cases) -> np.ndarray:
    """What can be known about a case without running the simulator."""
    below = downstream(network)
    kinds = list(KINDS)
    rows = []
    for case in cases:
        union = set().union(*(below[a] for a in case)) - set(case)
        counts = [sum(network.city.nodes[a].kind == k for a in case) for k in kinds]
        total = sum(len(below[a]) for a in case)
        rows.append([1, len(union), len(union) / len(network.ids), total, len(case), *counts])
    return np.array(rows, dtype=float)


def fit_linear(data, ridge: float = 1.0) -> np.ndarray:
    """Ridge regression from graph features to outage."""
    rows, targets = [], []
    for network, x, labels in data:
        cases = [tuple(network.ids[i] for i in np.flatnonzero(row[:, len(KINDS)])) for row in x]
        rows.append(graph_features(network, cases))
        targets.append(network.outage(labels, cases))
    a, b = np.vstack(rows), np.concatenate(targets)
    return np.linalg.solve(a.T @ a + ridge * np.eye(a.shape[1]), a.T @ b)


# ---------------------------------------------------------------- evaluation

def ranks(values: np.ndarray) -> np.ndarray:
    """Ranks from 0, with ties sharing their average rank."""
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    return (np.cumsum(counts) - (counts + 1) / 2)[inverse]


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def capture(truth: np.ndarray, guess: np.ndarray, top: int = TOP) -> float:
    """Damage of the `top` cases picked by `guess`, as a share of the true worst."""
    chosen = np.argsort(-guess, kind="stable")[:top]
    return float(truth[chosen].sum() / np.sort(truth)[-top:].sum())


def evaluate(models, linear, networks, set_name: str) -> list[dict]:
    rows = []
    for number, network in enumerate(networks):
        pairs = list(itertools.combinations(network.ids, 2))
        truth = network.outage(np.array([network.lost(p) for p in pairs]), pairs)
        singles = [(a,) for a in network.ids]
        alone = dict(zip(network.ids, network.outage(
            np.array([network.lost(s) for s in singles]), singles)))
        below = downstream(network)
        guesses = {
            "sum of single failures": np.array([alone[a] + alone[b] for a, b in pairs]),
            "downstream count": np.array([len((below[a] | below[b]) - {a, b}) for a, b in pairs]),
            "linear on graph features": graph_features(network, pairs) @ linear,
        }
        for seed, model in enumerate(models):
            guesses[f"GNN seed {seed}"] = model.predict(network, pairs)
        for method, guess in guesses.items():
            error = "" if method == "downstream count" else float(np.abs(guess - truth).mean())
            rows.append({"test": set_name, "network": number,
                         "assets": len(network.ids), "method": method,
                         "spearman": spearman(truth, guess),
                         "capture": capture(truth, guess), "mae": error})
    return rows


def summarise(rows) -> dict:
    """{test: {method: {metric: mean}}}, with GNN seeds averaged together."""
    groups: dict = {}
    for row in rows:
        method = "GNN" if row["method"].startswith("GNN") else row["method"]
        groups.setdefault(row["test"], {}).setdefault(method, []).append(row)
    return {test: {method: {
        metric: (statistics.mean(r[metric] for r in found) if found[0][metric] != "" else None)
        for metric in ("spearman", "capture", "mae")}
        for method, found in methods.items()} for test, methods in groups.items()}


def timing(model) -> list[dict]:
    result = []
    for label, settings in (("32 assets", {}), ("180 assets", dict(plants=6, substations=30, scale=6))):
        network = Network(generate_city(1, **settings))
        cases = random.Random(0).sample(list(itertools.combinations(network.ids, 2)), 256)
        start = time.perf_counter()
        for case in cases:
            network.lost(case)
        simulated = (time.perf_counter() - start) / len(cases)
        start = time.perf_counter()
        model.predict(network, cases, batch=64)
        predicted = (time.perf_counter() - start) / len(cases)
        result.append({"network": label, "simulator": 1000 * simulated, "gnn": 1000 * predicted})
    return result


def write_results(out: Path, rows, times, history, settings) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

    summary = summarise(rows)
    lines = ["# Surrogate model results", "",
             f"Trained on {settings['train']} networks, {settings['cases']} failure cases each, "
             f"{settings['epochs']} epochs. Tested on every failure pair of unseen networks.", "",
             f"- Spearman: how well the ranking of pairs matches (1 is perfect).",
             f"- Capture: damage of the method's top {TOP} pairs / damage of the true top {TOP}.",
             "- Error: mean absolute error in asset-hours.", ""]
    for test, methods in summary.items():
        lines += [f"## {test}", "", "| Method | Spearman | Capture | Error |", "|---|---|---|---|"]
        for method, m in methods.items():
            error = "-" if m["mae"] is None else f"{m['mae']:.1f}"
            lines.append(f"| {method} | {m['spearman']:.2f} | {m['capture']:.0%} | {error} |")
        lines.append("")
    lines += ["## Time per case (milliseconds)", "",
              "| Network | Simulator | GNN |", "|---|---|---|"]
    lines += [f"| {t['network']} | {t['simulator']:.2f} | {t['gnn']:.2f} |" for t in times]
    lines += ["", "Times depend on the machine."]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    methods = list(next(iter(summary.values())))
    figure, axis = plt.subplots(figsize=(8, 4))
    width = 0.38
    for i, (test, colour) in enumerate(zip(summary, ("#2a78d6", "#eb6834"))):
        values = [summary[test][m]["spearman"] for m in methods]
        bars = axis.bar(np.arange(len(methods)) + (i - 0.5) * width, values,
                        width - 0.03, label=test, color=colour)
        axis.bar_label(bars, fmt="%.2f", fontsize=8)
    axis.set_xticks(range(len(methods)), [m.replace(" on ", "\non ").replace(" of ", " of\n")
                                          for m in methods], fontsize=9)
    axis.set_ylabel("Spearman rank correlation")
    axis.set_title("Ranking failure pairs in unseen networks", pad=30)
    axis.legend(frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    axis.spines[["top", "right"]].set_visible(False)
    figure.tight_layout()
    figure.savefig(out / "comparison.png", dpi=130)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and test the surrogate")
    parser.add_argument("--quick", action="store_true", help="tiny run to check it works")
    parser.add_argument("--out")
    args = parser.parse_args()
    settings = (dict(train=4, cases=64, epochs=2, test=2, large=1, seeds=1) if args.quick
                else dict(train=200, cases=160, epochs=40, test=20, large=10, seeds=3))
    out = Path(args.out or ("data/surrogate" if args.quick else "experiments/results/surrogate"))

    # Seeds for training, and the two test sets, never overlap.
    data = training_data(range(1000, 1000 + settings["train"]), settings["cases"])
    models = []
    for seed in range(settings["seeds"]):
        model = GNN(seed=seed)
        history = model.train(data, settings["epochs"], seed=seed)
        print(f"model {seed}: training error {history[0]:.4f} -> {history[-1]:.4f}", flush=True)
        models.append(model)
    linear = fit_linear(data)
    rows = evaluate(models, linear,
                    [random_network(s) for s in range(5000, 5000 + settings["test"])],
                    "same size as training")
    rows += evaluate(models, linear,
                     [random_network(s, large=True) for s in range(6000, 6000 + settings["large"])],
                     "about twice as large")
    write_results(out, rows, timing(models[0]), history, settings)
    print((out / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
