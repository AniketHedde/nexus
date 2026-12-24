import json
from pathlib import Path

from experiments.run import run
from nexus.generate import generate_city
from nexus.optimize import (cost, exhaustive, explain_plan, greedy, local_search,
                            score)

CONFIG = Path(__file__).parents[1] / "experiments" / "configs" / "quick.json"


def test_search_methods_are_ordered():
    city = generate_city(1, plants=1, substations=2, scale=0.25)
    plans = [f(city, 4) for f in (exhaustive, local_search, greedy)]
    assert all(cost(p) <= 4 for p in plans)
    best, local, simple = [score(city, p) for p in plans]
    assert best <= local + 1e-9 <= simple + 2e-9


def test_every_upgrade_has_an_explanation():
    city = generate_city(1, plants=1, substations=2, scale=0.25)
    plan = greedy(city, 4)
    texts = explain_plan(city, plan)
    assert len(texts) == len(plan) and all(texts)


def test_same_settings_give_same_results(tmp_path):
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    run(config, tmp_path / "a", workers=1)
    run(config, tmp_path / "b", workers=2)
    for name in ("summary.md", "optimisers.csv", "sensitivity.csv"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
