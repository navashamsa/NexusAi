
import pytest

from fastapi.testclient import TestClient

from backend.main import app
from backend.simulator.enterprise import (
    enterprise_simulator,
)


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_environment():
    enterprise_simulator.reset()
    yield
    enterprise_simulator.reset()


def test_supported_failures():
    response = client.get("/failures/types")

    assert response.status_code == 200
    assert len(response.json()["failures"]) == 6


@pytest.mark.parametrize(
    "failure_type, expected_status",
    [
        ("service_unavailable", "failed"),
        ("request_timeout", "failed"),
        ("token_expired", "failed"),
        ("database_connection", "failed"),
        ("high_latency", "degraded"),
        ("unknown_error", "failed"),
    ]
)
def test_inject_failure(
    failure_type,
    expected_status
):
    response = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": failure_type}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["service"]["status"] == expected_status
    assert data["service"]["error_count"] == 1
    assert data["event"]["event_type"] == "failure_injected"


def test_service_restart():
    client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"}
    )

    response = client.post(
        "/services/SVC-001/restart"
    )

    assert response.status_code == 200

    service = response.json()["service"]

    assert service["status"] == "healthy"
    assert service["restart_count"] == 1
    assert service["last_error"] is None
    assert service["response_time_ms"] == 120


def test_invalid_service():
    response = client.post(
        "/services/SVC-999/inject-failure",
        json={"failure_type": "service_unavailable"}
    )

    assert response.status_code == 404


def test_invalid_failure_type():
    response = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "invalid_failure"}
    )

    assert response.status_code == 422


def test_operational_events():
    client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"}
    )

    response = client.get("/events")

    assert response.status_code == 200

    events = response.json()["events"]

    assert events[0]["event_type"] == "failure_injected"
    assert events[0]["service_id"] == "SVC-001"


def test_simulator_reset():
    client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"}
    )

    response = client.post("/simulator/reset")

    assert response.status_code == 200
    assert response.json()["summary"]["healthy"] == 4
    assert response.json()["summary"]["failed"] == 0
