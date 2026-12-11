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


def create_recovering_incident(failure_type="service_unavailable"):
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

    if failure_type == "service_unavailable":
        requested = client.post(f"/incidents/{incident_id}/approval-request")
        assert requested.status_code == 200
        approved = client.post(
            f"/incidents/{incident_id}/approval",
            json={"approved": True, "approver": "test-operator"},
        )
        assert approved.status_code == 200

    recovered = client.post(f"/incidents/{incident_id}/recover")
    assert recovered.status_code == 200
    expected_status = (
        "investigating"
        if failure_type == "high_latency"
        else "recovering"
    )
    assert recovered.json()["incident_status"] == expected_status
    return incident_id


def test_validation_passes_and_resolves_recovered_incident():
    incident_id = create_recovering_incident()

    response = client.post(f"/incidents/{incident_id}/validate")

    assert response.status_code == 200
    result = response.json()
    assert result["validation_status"] == "passed"
    assert result["incident_status"] == "resolved"
    assert result["service_status"] == "healthy"
    assert all(result["checks"].values())

    incident = client.get(f"/incidents/{incident_id}").json()
    assert incident["status"] == "resolved"
    assert incident["resolved_at"] is not None
    assert incident["validation_status"] == "passed"


def test_validation_failure_escalates_incident():
    incident_id = create_recovering_incident()

    failed = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "unknown_error"},
    )
    assert failed.status_code == 200

    response = client.post(f"/incidents/{incident_id}/validate")

    assert response.status_code == 200
    result = response.json()
    assert result["validation_status"] == "failed"
    assert result["incident_status"] == "escalated"
    assert result["service_status"] == "failed"
    assert not result["checks"]["service_healthy"]

    incident = client.get(f"/incidents/{incident_id}").json()
    assert incident["status"] == "escalated"
    assert incident["resolved_at"] is None


def test_validation_requires_recovery():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200

    scan = client.post("/agents/monitoring/scan")
    incident_id = scan.json()["incidents"][0]["incident_id"]

    response = client.post(f"/incidents/{incident_id}/validate")

    assert response.status_code == 409


def test_validation_rejects_diagnostic_only_recovery():
    incident_id = create_recovering_incident("high_latency")

    # The helper leaves diagnostic incidents investigating rather than recovering.
    incident = client.get(f"/incidents/{incident_id}").json()
    assert incident["status"] == "investigating"

    response = client.post(f"/incidents/{incident_id}/validate")

    assert response.status_code == 409


def test_invalid_incident_id():
    response = client.post("/incidents/INC-INVALID/validate")

    assert response.status_code == 404
