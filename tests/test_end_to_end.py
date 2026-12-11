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


def test_high_risk_incident_completes_full_governed_lifecycle():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200

    first_run = client.post("/agents/orchestration/run")
    assert first_run.status_code == 200
    paused = first_run.json()
    incident_id = paused["incident_id"]
    assert paused["incident_status"] == "awaiting_approval"
    assert paused["stages"] == ["monitoring", "investigation", "governance"]

    knowledge = client.get(f"/incidents/{incident_id}/knowledge")
    assert knowledge.status_code == 200
    assert knowledge.json()["results"][0]["metadata"]["error_code"] == "HTTP_503"

    audit_before_approval = client.get(f"/incidents/{incident_id}/audit")
    assert audit_before_approval.status_code == 200
    assert [event["action"] for event in audit_before_approval.json()["events"]] == [
        "incident_created",
        "investigation_completed",
        "approval_requested",
    ]

    decision = client.post(
        f"/incidents/{incident_id}/approval",
        json={"approved": True, "approver": "e2e-operator"},
    )
    assert decision.status_code == 200
    assert decision.json()["incident_status"] == "investigating"

    resumed = client.post(
        "/agents/orchestration/run",
        json={"incident_id": incident_id},
    )
    assert resumed.status_code == 200
    completed = resumed.json()
    assert completed["status"] == "completed"
    assert completed["incident_status"] == "resolved"
    assert completed["stages"] == ["monitoring", "recovery", "validation"]

    incident = client.get(f"/incidents/{incident_id}")
    assert incident.status_code == 200
    assert incident.json()["status"] == "resolved"

    audit_after_completion = client.get(f"/incidents/{incident_id}/audit")
    assert audit_after_completion.status_code == 200
    assert [event["action"] for event in audit_after_completion.json()["events"]] == [
        "incident_created",
        "investigation_completed",
        "approval_requested",
        "approval_decided",
        "recovery_completed",
        "validation_completed",
    ]


def test_diagnostic_incident_stops_without_claiming_recovery():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "high_latency"},
    )
    assert injected.status_code == 200

    result = client.post("/agents/orchestration/run")
    assert result.status_code == 200
    body = result.json()
    assert body["status"] == "stopped"
    assert body["incident_status"] == "investigating"
    assert body["recovery"]["action"] == "run_latency_diagnostics"
    assert body["recovery"]["incident_status"] == "investigating"
    assert body["validation"] is None


def test_clean_environment_reports_no_active_incidents():
    response = client.post("/agents/orchestration/run")
    assert response.status_code == 200
    assert response.json()["message"] == "Monitoring completed; no active incidents found."
