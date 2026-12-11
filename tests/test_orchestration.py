import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator
from backend.governance.governance_service import governance_service


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_environment():
    enterprise_simulator.reset()
    incident_registry.reset()
    governance_service.reset()
    yield
    enterprise_simulator.reset()
    incident_registry.reset()
    governance_service.reset()


def test_orchestration_requests_approval_before_high_risk_recovery():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200

    response = client.post("/agents/orchestration/run")

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "stopped"
    assert result["stages"] == [
        "monitoring",
        "investigation",
        "governance",
    ]
    assert result["incident_status"] == "awaiting_approval"
    assert result["investigation"]["provider"] == "deterministic-demo"
    assert result["governance"]["approval"]["status"] == "pending"
    assert result["recovery"] is None

    approved = client.post(
        f"/incidents/{result['incident_id']}/approval",
        json={"approved": True, "approver": "test-operator"},
    )
    assert approved.status_code == 200

    resumed = client.post(
        "/agents/orchestration/run",
        json={"incident_id": result["incident_id"]},
    )
    assert resumed.status_code == 200
    resumed_result = resumed.json()
    assert resumed_result["status"] == "completed"
    assert resumed_result["stages"] == [
        "monitoring",
        "recovery",
        "validation",
    ]
    assert resumed_result["incident_status"] == "resolved"
    assert resumed_result["recovery"]["executed"] is True
    assert resumed_result["validation"]["validation_status"] == "passed"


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
