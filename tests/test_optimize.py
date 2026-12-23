from nexus.generate import generate_city
from nexus.optimize import Upgrade, apply, greedy, outage, score
from nexus.simulate import Event


def test_apply_leaves_original_untouched():
    city = generate_city()
    before = city.nodes["HOSP1"].backup_hours
    new = apply(city, [Upgrade("backup", "HOSP1")])
    assert new.nodes["HOSP1"].backup_hours == before + 12
    assert city.nodes["HOSP1"].backup_hours == before


def test_outage_counts_hours_lost():
    events = [
        Event(0, "A", "failed", "initial failure"),
        Event(0, "H", "degraded", "no water"),
        Event(8, "H", "failed", "no power"),
    ]
    assert outage(events) == 0.5 * 24 + 0.5 * 16


def test_plan_stays_in_budget_and_helps():
    city = generate_city()
    plan = greedy(city, budget=4)
    assert sum(u.cost for u in plan) <= 4
    assert score(city, plan) < score(city, [])
