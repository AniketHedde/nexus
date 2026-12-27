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


def test_demo_mode_saves_plans_and_runs_one_search_at_a_time(monkeypatch):
    monkeypatch.setenv("NEXUS_READ_ONLY", "1")
    service._plans.clear()
    first = service.recommend(3, 0.5, "small")
    with service._searching:  # as if someone else's search were running
        assert service.recommend(3, 0.5, "small") is first
        with pytest.raises(service.Busy):
            service.recommend(2, 0.5, "small")
    assert service.recommend(2, 0.5, "small")["upgrades"] is not None


def test_demo_editing_needs_the_password(monkeypatch):
    service._wrong.clear()
    assert service.may_edit("")  # a local copy needs no password
    monkeypatch.setenv("NEXUS_READ_ONLY", "1")
    assert not service.may_edit("anything-at-all")  # none set
    monkeypatch.setenv("NEXUS_EDIT_PASSWORD", "short")
    assert not service.may_edit("short")  # too short to count
    monkeypatch.setenv("NEXUS_EDIT_PASSWORD", "a-long-test-password")
    assert service.may_edit("a-long-test-password")
    for _ in range(service.MAX_WRONG_PASSWORDS):
        assert not service.may_edit("wrong")
    with pytest.raises(service.TooManyAttempts):
        service.may_edit("a-long-test-password")
    service._wrong.clear()


def test_editing_forgets_saved_plans(monkeypatch):
    monkeypatch.setenv("NEXUS_READ_ONLY", "1")
    service.recommend(1, 0.5, "small")
    assert service._plans
    service.changed()
    assert not service._plans
