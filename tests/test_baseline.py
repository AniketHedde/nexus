"""Recorded behaviour of the default city.

If a test here fails, results have changed. Update the numbers only when
the change is intended, and say why in the commit message.
"""

import pytest

from nexus.analyze import rank
from nexus.generate import generate_city
from nexus.optimize import greedy, score
from nexus.simulate import final_status, simulate


@pytest.mark.parametrize("asset, failed, degraded", [
    ("SUB1", 5, 0),
    ("SUB3", 14, 5),
    ("TOWER2", 3, 3),
    ("PLANT1", 32, 0),
])
def test_cascades(asset, failed, degraded):
    status = list(final_status(simulate(generate_city(), [asset])).values())
    assert (status.count("failed"), status.count("degraded")) == (failed, degraded)


def test_top_of_ranking():
    top = [(r["asset"], r["damage"]) for r in rank(generate_city())[:5]]
    assert top == [("PLANT1", 31.0), ("SUB3", 15.5), ("EXC2", 12.0),
                   ("SUB6", 12.0), ("WTP1", 8.0)]


def test_optimiser():
    city = generate_city()
    assert score(city, []) == pytest.approx(80.78125)
    assert score(city, greedy(city, budget=4)) == pytest.approx(72.0625)
