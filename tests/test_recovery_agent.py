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


def create_investigated_incident(failure_type="service_unavailable"):
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": failure_type},
    )
    assert injected.status_code == 200

    scan = client.post("/agents/monitoring/scan")
    assert scan.status_code == 200
    incident_id = scan.json()["incidents"][0]["incident_id"]

    investigated = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )
    assert investigated.status_code == 200
    return incident_id


def approve_high_risk_recovery(incident_id):
    requested = client.post(f"/incidents/{incident_id}/approval-request")
    assert requested.status_code == 200
    decided = client.post(
        f"/incidents/{incident_id}/approval",
        json={"approved": True, "approver": "test-operator"},
    )
    assert decided.status_code == 200


def test_restart_recovery_restores_service_and_moves_incident_to_recovering():
    incident_id = create_investigated_incident()
    approve_high_risk_recovery(incident_id)

    response = client.post(f"/incidents/{incident_id}/recover")

    assert response.status_code == 200
    result = response.json()
    assert result["action"] == "restart_service"
    assert result["executed"] is True
    assert result["incident_status"] == "recovering"
    assert result["service_status"] == "healthy"

    incident = client.get(f"/incidents/{incident_id}").json()
    service = client.get("/services/SVC-001").json()
    assert incident["status"] == "recovering"
    assert incident["recovery_action"] == "restart_service"
    assert incident["recovery_attempts"] == 1
    assert service["status"] == "healthy"
    assert service["restart_count"] == 1


@pytest.mark.parametrize(
    "failure_type, expected_action",
    [
        ("request_timeout", "controlled_retry"),
        ("token_expired", "refresh_token"),
        ("database_connection", "reconnect_database"),
    ],
)
def test_recovery_uses_failure_specific_allowlisted_action(
    failure_type,
    expected_action,
):
    incident_id = create_investigated_incident(failure_type)

    if failure_type == "database_connection":
        approve_high_risk_recovery(incident_id)

    response = client.post(f"/incidents/{incident_id}/recover")

    assert response.status_code == 200
    assert response.json()["action"] == expected_action
    assert response.json()["incident_status"] == "recovering"


def test_latency_diagnostics_does_not_claim_recovery():
    incident_id = create_investigated_incident("high_latency")

    response = client.post(f"/incidents/{incident_id}/recover")

    assert response.status_code == 200
    assert response.json()["action"] == "run_latency_diagnostics"
    assert response.json()["incident_status"] == "investigating"
    assert response.json()["service_status"] == "degraded"


def test_unknown_error_escalates_without_mutating_service():
    incident_id = create_investigated_incident("unknown_error")

    response = client.post(f"/incidents/{incident_id}/recover")

    assert response.status_code == 200
    assert response.json()["action"] == "escalate_human"
    assert response.json()["executed"] is False
    assert response.json()["incident_status"] == "escalated"
    assert client.get("/services/SVC-001").json()["status"] == "failed"


def test_recovery_requires_investigation():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200

    scan = client.post("/agents/monitoring/scan")
    incident_id = scan.json()["incidents"][0]["incident_id"]

    response = client.post(f"/incidents/{incident_id}/recover")

    assert response.status_code == 409


def test_recovery_rejects_action_that_differs_from_recommendation():
    incident_id = create_investigated_incident()

    response = client.post(
        f"/incidents/{incident_id}/recover",
        json={"action": "controlled_retry"},
    )

    assert response.status_code == 422
