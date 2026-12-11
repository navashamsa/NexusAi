import pytest
from fastapi.testclient import TestClient

from backend.governance.governance_service import governance_service
from backend.main import app
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator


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
    incident_id = scan.json()["incidents"][0]["incident_id"]
    investigated = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )
    assert investigated.status_code == 200
    return incident_id


def test_high_risk_approval_request_moves_incident_to_awaiting_approval():
    incident_id = create_investigated_incident()

    response = client.post(f"/incidents/{incident_id}/approval-request")

    assert response.status_code == 200
    result = response.json()
    assert result["approval"]["action"] == "restart_service"
    assert result["approval"]["status"] == "pending"
    assert result["incident_status"] == "awaiting_approval"
    assert client.get(f"/incidents/{incident_id}").json()["status"] == "awaiting_approval"


def test_approval_allows_high_risk_recovery():
    incident_id = create_investigated_incident()
    requested = client.post(f"/incidents/{incident_id}/approval-request")
    assert requested.status_code == 200

    approved = client.post(
        f"/incidents/{incident_id}/approval",
        json={
            "approved": True,
            "approver": "operations-manager",
            "reason": "Approved for controlled demo recovery.",
        },
    )

    assert approved.status_code == 200
    assert approved.json()["approval"]["status"] == "approved"
    assert approved.json()["incident_status"] == "investigating"

    recovered = client.post(f"/incidents/{incident_id}/recover")
    assert recovered.status_code == 200
    assert recovered.json()["incident_status"] == "recovering"


def test_rejected_approval_escalates_incident():
    incident_id = create_investigated_incident()
    requested = client.post(f"/incidents/{incident_id}/approval-request")
    assert requested.status_code == 200

    rejected = client.post(
        f"/incidents/{incident_id}/approval",
        json={"approved": False, "approver": "operations-manager"},
    )

    assert rejected.status_code == 200
    assert rejected.json()["approval"]["status"] == "rejected"
    assert rejected.json()["incident_status"] == "escalated"


def test_low_risk_action_does_not_require_approval():
    incident_id = create_investigated_incident("request_timeout")

    response = client.post(f"/incidents/{incident_id}/approval-request")

    assert response.status_code == 409


def test_approval_requires_existing_request():
    incident_id = create_investigated_incident()

    response = client.post(
        f"/incidents/{incident_id}/approval",
        json={"approved": True, "approver": "operations-manager"},
    )

    assert response.status_code == 409
