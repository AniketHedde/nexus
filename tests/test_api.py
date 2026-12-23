import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from api.main import app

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
