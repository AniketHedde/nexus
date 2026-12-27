import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from api.main import app
from nexus import scenario, service

client = TestClient(app)


def test_city():
    response = client.get("/city")
    assert response.status_code == 200
    assert len(response.json()["nodes"]) == 32


def test_simulate():
    response = client.post("/simulate", json={"assets": ["SUB1"]})
    assert response.status_code == 200
    assert response.json()["status"]["SUB1"] == "failed"


def test_bad_input():
    assert client.post("/simulate", json={"assets": ["NOPE"]}).status_code == 400
    assert client.post("/simulate", json={"assets": []}).status_code == 422


def test_scenarios():
    names = [s["name"] for s in client.get("/scenarios").json()]
    assert {"small", "default", "large"} <= set(names)
    for name in ("small", "large"):
        assert client.get("/city", params={"scenario": name}).status_code == 200
        response = client.post("/simulate", json={"assets": ["SUB1"], "scenario": name})
        assert response.status_code == 200
    assert client.get("/city", params={"scenario": "nope"}).status_code == 404


def test_scenario_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(scenario, "USER_FOLDER", tmp_path / "scenarios")
    source = client.get("/scenarios/small").json()
    body = {"name": "mine", "nodes": source["nodes"], "edges": source["edges"]}

    assert client.post("/scenarios", json=body).status_code == 201
    assert client.post("/scenarios", json=body).status_code == 409
    body["edges"] = body["edges"][:-1]
    assert client.put("/scenarios/mine", json=body).status_code == 200
    assert len(client.get("/scenarios/mine").json()["edges"]) == len(body["edges"])
    assert client.put("/scenarios/small", json=body).status_code == 403
    assert client.delete("/scenarios/mine").status_code == 204
    assert client.get("/scenarios/mine").status_code == 404


def test_read_only_demo(monkeypatch):
    assert client.get("/config").json() == {"read_only": False, "can_unlock": False}
    monkeypatch.setenv("NEXUS_READ_ONLY", "1")
    assert client.get("/config").json() == {"read_only": True, "can_unlock": False}
    body = {"name": "mine", "nodes": [], "edges": []}
    assert client.post("/scenarios", json=body).status_code == 403
    assert client.put("/scenarios/small", json=body).status_code == 403
    assert client.delete("/scenarios/small").status_code == 403
    assert client.post("/simulate", json={"assets": ["SUB1"]}).status_code == 200


def test_demo_password(monkeypatch):
    service._wrong.clear()
    monkeypatch.setenv("NEXUS_READ_ONLY", "1")
    monkeypatch.setenv("NEXUS_EDIT_PASSWORD", "a-long-test-password")
    assert client.get("/config").json()["can_unlock"] is True
    wrong = {"X-Edit-Password": "nope"}
    right = {"X-Edit-Password": "a-long-test-password"}
    assert client.post("/unlock", headers=wrong).status_code == 403
    assert client.post("/unlock", headers=right).status_code == 200
    service._wrong.clear()
