
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == "NEXUS AI"
    assert response.json()["status"] == "running"


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_agents():
    response = client.get("/agents")

    assert response.status_code == 200

    data = response.json()

    assert data["total_agents"] == 6
    assert len(data["agents"]) == 6
    assert data["agents"][0]["status"] == "available"
    assert data["agents"][1]["status"] == "available"
    assert data["agents"][2]["status"] == "available"
    assert data["agents"][3]["status"] == "available"
    assert data["agents"][4]["status"] == "available"
    assert data["agents"][5]["status"] == "available"

