import pytest
from fastapi.testclient import TestClient

from backend.database.sqlite_store import SQLiteStore
from backend.main import app
from backend.models.incident import Incident, IncidentSeverity
from backend.services.incident_registry import IncidentRegistry, incident_registry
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


def test_sqlite_store_rehydrates_incident(tmp_path):
    store = SQLiteStore(str(tmp_path / "nexus.db"))
    registry = IncidentRegistry(store=store)
    incident = Incident(
        service_id="SVC-001",
        service_name="API Gateway",
        title="Persistence test",
        description="Test incident persistence",
        severity=IncidentSeverity.HIGH,
    )

    saved, created = registry.create_incident(incident)
    rehydrated = IncidentRegistry(store=store).get_incident(saved.incident_id)

    assert created is True
    assert rehydrated is not None
    assert rehydrated.incident_id == incident.incident_id
    assert rehydrated.service_id == "SVC-001"
    assert rehydrated.status.value == "open"


def test_audit_endpoint_records_incident_lifecycle():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "request_timeout"},
    )
    assert injected.status_code == 200

    scan = client.post("/agents/monitoring/scan")
    incident_id = scan.json()["incidents"][0]["incident_id"]
    investigated = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )
    assert investigated.status_code == 200
    recovered = client.post(f"/incidents/{incident_id}/recover")
    assert recovered.status_code == 200
    validated = client.post(f"/incidents/{incident_id}/validate")
    assert validated.status_code == 200

    response = client.get(f"/incidents/{incident_id}/audit")

    assert response.status_code == 200
    result = response.json()
    assert result["total_events"] == 4
    assert [event["action"] for event in result["events"]] == [
        "incident_created",
        "investigation_completed",
        "recovery_completed",
        "validation_completed",
    ]
    assert all(event["incident_id"] == incident_id for event in result["events"])


def test_audit_endpoint_rejects_unknown_incident():
    response = client.get("/incidents/INC-INVALID/audit")

    assert response.status_code == 404
