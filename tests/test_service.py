import json

import pytest

from nexus import service


def test_results_can_be_sent_as_json():
    json.dumps(service.city_data())
    json.dumps(service.run_simulation(["sub3"]))
    json.dumps(service.ranking())
    json.dumps(service.recommend(budget=2))


def test_unknown_asset():
    with pytest.raises(ValueError):
        service.run_simulation(["NOPE"])
