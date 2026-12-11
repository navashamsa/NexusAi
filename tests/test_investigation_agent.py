import pytest

from fastapi.testclient import TestClient

from backend.agents.investigation_agent import (
    InvestigationAgent,
)
from backend.main import app
from backend.models.investigation import InvestigationMode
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


def create_incident(failure_type="service_unavailable"):
    response = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": failure_type},
    )
    assert response.status_code == 200

    scan = client.post("/agents/monitoring/scan")
    assert scan.status_code == 200
    return scan.json()["incidents"][0]["incident_id"]


@pytest.mark.parametrize(
    "failure_type, expected_code, expected_action",
    [
        ("service_unavailable", "HTTP_503", "Restart the service."),
        ("request_timeout", "HTTP_504", "Perform a controlled retry after checking downstream latency."),
        ("token_expired", "HTTP_401", "Refresh the authentication token and retry the request."),
        ("database_connection", "DB_CONNECTION_REFUSED", "Reconnect to the database after checking database availability."),
        ("high_latency", "HIGH_LATENCY", "Run latency diagnostics and inspect downstream dependencies."),
    ],
)
def test_demo_investigation_maps_failure(
    failure_type,
    expected_code,
    expected_action,
):
    incident_id = create_incident(failure_type)

    response = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "demo"
    assert result["provider"] == "deterministic-demo"
    assert result["evidence_summary"]["error_code"] == expected_code
    assert result["recommended_action"] == expected_action
    assert 0 < result["confidence"] <= 1


def test_unknown_error_recommends_escalation():
    incident_id = create_incident("unknown_error")

    response = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["confidence"] < 0.5
    assert "Escalate" in result["recommended_action"]


def test_investigation_updates_incident_without_recovery():
    incident_id = create_incident()

    response = client.post(
        f"/incidents/{incident_id}/investigate",
        json={"mode": "demo"},
    )
    assert response.status_code == 200

    incident = client.get(f"/incidents/{incident_id}").json()
    assert incident["status"] == "investigating"
    assert incident["root_cause"]
    assert incident["recommended_action"] == "Restart the service."
    assert incident["recovery_action"] is None
    assert incident["investigation_mode"] == "demo"


def test_investigation_defaults_to_configured_demo_mode():
    incident_id = create_incident()

    response = client.post(f"/incidents/{incident_id}/investigate")

    assert response.status_code == 200
    assert response.json()["mode"] == InvestigationMode.DEMO.value


def test_invalid_incident_id():
    response = client.post(
        "/incidents/INC-INVALID/investigate",
        json={"mode": "demo"},
    )

    assert response.status_code == 404


def test_ai_investigation_uses_injected_provider():
    incident_id = create_incident()
    incident = incident_registry.get_incident(incident_id)

    class StubProvider:
        provider = "stub-ai"

        def investigate(self, _incident):
            return {
                "probable_root_cause": "Stub provider diagnosis",
                "confidence": 0.8,
                "uncertainty": "Stub uncertainty",
                "recommended_action": "Review the service manually.",
                "rationale": "Stub rationale",
            }

    result = InvestigationAgent(ai_provider=StubProvider()).investigate(
        incident,
        InvestigationMode.AI,
    )

    assert result.mode == InvestigationMode.AI
    assert result.provider == "stub-ai"
    assert result.probable_root_cause == "Stub provider diagnosis"
