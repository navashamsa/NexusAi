
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_get_all_services():
    response = client.get("/services")

    assert response.status_code == 200
    assert response.json()["total_services"] == 4
    assert len(response.json()["services"]) == 4


def test_service_summary():
    response = client.get("/services/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["total_services"] == 4
    assert data["healthy"] == 4
    assert data["degraded"] == 0
    assert data["failed"] == 0
    assert data["recovering"] == 0


def test_get_valid_service():
    response = client.get("/services/SVC-001")

    assert response.status_code == 200
    assert response.json()["name"] == "Order Processing"
    assert response.json()["status"] == "healthy"


def test_get_invalid_service():
    response = client.get("/services/SVC-999")

    assert response.status_code == 404
