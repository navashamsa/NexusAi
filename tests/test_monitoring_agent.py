
import pytest

from fastapi.testclient import TestClient

from backend.main import app

from backend.services.incident_registry import (
    incident_registry,
)

from backend.simulator.enterprise import (
    enterprise_simulator,
)


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_environment():
    enterprise_simulator.reset()
    incident_registry.reset()

    yield

    enterprise_simulator.reset()
    incident_registry.reset()


def inject_failure(
    service_id="SVC-001",
    failure_type="service_unavailable"
):
    response = client.post(
        f"/services/{service_id}/inject-failure",
        json={"failure_type": failure_type}
    )

    assert response.status_code == 200


def test_scan_healthy_environment():
    response = client.post(
        "/agents/monitoring/scan"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["services_scanned"] == 4
    assert data["failures_detected"] == 0
    assert data["incidents_created"] == 0


def test_detect_failed_service():
    inject_failure()

    response = client.post(
        "/agents/monitoring/scan"
    )

    data = response.json()

    assert response.status_code == 200
    assert data["failures_detected"] == 1
    assert data["incidents_created"] == 1


def test_incident_severity():
    inject_failure()

    response = client.post(
        "/agents/monitoring/scan"
    )

    incident = response.json()["incidents"][0]

    assert incident["severity"] == "critical"
    assert incident["status"] == "open"
    assert incident["error_code"] == "HTTP_503"


def test_detect_degraded_service():
    inject_failure(
        failure_type="high_latency"
    )

    response = client.post(
        "/agents/monitoring/scan"
    )

    incident = response.json()["incidents"][0]

    assert incident["severity"] == "medium"
    assert incident["evidence"]["service_status"] == "degraded"


def test_duplicate_prevention():
    inject_failure()

    first = client.post(
        "/agents/monitoring/scan"
    ).json()

    second = client.post(
        "/agents/monitoring/scan"
    ).json()

    assert first["incidents_created"] == 1
    assert second["incidents_created"] == 0
    assert second["duplicates_skipped"] == 1


def test_multiple_service_failures():
    inject_failure("SVC-001")
    inject_failure("SVC-002", "token_expired")

    response = client.post(
        "/agents/monitoring/scan"
    )

    assert response.json()["incidents_created"] == 2


def test_get_incidents():
    inject_failure()

    client.post("/agents/monitoring/scan")

    response = client.get("/incidents")

    assert response.status_code == 200
    assert response.json()["total_incidents"] == 1


def test_get_incident_by_id():
    inject_failure()

    scan = client.post(
        "/agents/monitoring/scan"
    ).json()

    incident_id = scan["incidents"][0]["incident_id"]

    response = client.get(
        f"/incidents/{incident_id}"
    )

    assert response.status_code == 200
    assert response.json()["incident_id"] == incident_id


def test_invalid_incident_id():
    response = client.get(
        "/incidents/INC-INVALID"
    )

    assert response.status_code == 404


def test_incident_summary():
    inject_failure()

    client.post("/agents/monitoring/scan")

    response = client.get("/incidents/summary")

    assert response.status_code == 200
    assert response.json()["total_incidents"] == 1
    assert response.json()["open"] == 1


def test_reset_clears_incidents():
    inject_failure()

    client.post("/agents/monitoring/scan")
    client.post("/simulator/reset")

    response = client.get("/incidents")

    assert response.json()["total_incidents"] == 0
