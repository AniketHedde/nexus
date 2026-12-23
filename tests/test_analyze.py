from nexus.analyze import overlap, rank
from nexus.generate import generate_city


def test_ranking_covers_every_asset_worst_first():
    city = generate_city()
    rows = rank(city)
    damage = [r["damage"] for r in rows]
    assert {r["asset"] for r in rows} == set(city.nodes)
    assert damage == sorted(damage, reverse=True)


def test_services_cause_no_knock_on_damage():
    city = generate_city()
    for row in rank(city):
        if city.nodes[row["asset"]].sector == "service":
            assert row["damage"] == 0


def test_overlap():
    rows = [{"asset": "A"}, {"asset": "B"}, {"asset": "C"}]
    assert overlap(rows, {"A": 3, "B": 1, "C": 2}, top=2) == 1
