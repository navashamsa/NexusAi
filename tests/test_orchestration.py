import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_environment():
    enterprise_simulator.reset()
    incident_registry.reset()
    yield
    enterprise_simulator.reset()
    incident_registry.reset()


def test_orchestration_runs_complete_incident_lifecycle():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200

    response = client.post("/agents/orchestration/run")

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["stages"] == [
        "monitoring",
        "investigation",
        "recovery",
        "validation",
    ]
    assert result["incident_status"] == "resolved"
    assert result["investigation"]["provider"] == "deterministic-demo"
    assert result["recovery"]["executed"] is True
    assert result["validation"]["validation_status"] == "passed"


def test_orchestration_escalates_unknown_failure_without_validation():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "unknown_error"},
    )
    assert injected.status_code == 200

    response = client.post("/agents/orchestration/run")

    assert response.status_code == 200
    result = response.json()
    assert result["incident_status"] == "escalated"
    assert result["stages"] == ["monitoring", "investigation", "recovery"]
    assert result["validation"] is None


def test_orchestration_stops_for_diagnostic_only_recovery():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "high_latency"},
    )
    assert injected.status_code == 200

    response = client.post("/agents/orchestration/run")

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "stopped"
    assert result["incident_status"] == "investigating"
    assert result["stages"] == ["monitoring", "investigation", "recovery"]
    assert result["validation"] is None


def test_orchestration_reports_no_active_incidents():
    response = client.post("/agents/orchestration/run")

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["incident_id"] is None
    assert result["stages"] == ["monitoring"]
    assert result["scan"]["incidents"] == []


def test_orchestration_rejects_unknown_incident():
    response = client.post(
        "/agents/orchestration/run",
        json={"incident_id": "INC-INVALID"},
    )

    assert response.status_code == 404
