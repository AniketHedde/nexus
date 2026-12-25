import pytest

from nexus import scenario, service
from nexus.generate import generate_city
from nexus.scenario_store import ReadOnlyScenario, ScenarioExists


@pytest.fixture(autouse=True)
def temporary_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(scenario, "USER_FOLDER", tmp_path / "scenarios")


def tiny():
    data = generate_city(plants=1, substations=2, scale=0.25).to_dict()
    return data["nodes"], data["edges"]


def test_create_edit_delete():
    nodes, edges = tiny()
    created = service.create_scenario("mine", "test", nodes, edges)
    assert created["editable"] and "mine" in scenario.names()

    service.update_scenario("mine", "changed", nodes, edges[:-1])
    assert len(service.scenario_network("mine")["edges"]) == len(edges) - 1

    service.delete_scenario("mine")
    assert "mine" not in scenario.names()


def test_built_in_scenarios_cannot_change():
    nodes, edges = tiny()
    with pytest.raises(ScenarioExists):
        service.create_scenario("default", "", nodes, edges)
    with pytest.raises(ReadOnlyScenario):
        service.update_scenario("default", "", nodes, edges)
    with pytest.raises(ReadOnlyScenario):
        service.delete_scenario("default")


@pytest.mark.parametrize("name", ["../x", "A b", "con", "", "x" * 41])
def test_bad_names(name):
    with pytest.raises(ValueError):
        service.create_scenario(name, "", *tiny())


def test_invalid_network_is_not_saved():
    nodes, edges = tiny()
    with pytest.raises(ValueError):
        service.create_scenario("broken", "", nodes, edges + [edges[0]])
    assert "broken" not in scenario.names()


def test_simulation_with_upgrades():
    plain = service.run_simulation(["PLANT1"])
    better = service.run_simulation(
        ["PLANT1"], upgrades=[{"kind": "capacity", "asset": "PLANT2"}])
    assert len(better["status"]) < len(plain["status"])
    with pytest.raises(ValueError):
        service.run_simulation(["PLANT1"], upgrades=[{"kind": "backup", "asset": "NOPE"}])


def test_time_limit_returns_partial_plan(monkeypatch):
    monkeypatch.setenv("NEXUS_OPTIMIZE_SECONDS", "0")
    result = service.recommend(budget=10)
    assert result["complete"] is False and result["upgrades"] == []
