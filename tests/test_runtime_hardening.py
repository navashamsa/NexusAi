from fastapi.testclient import TestClient

from backend.config.settings import Settings
from backend.main import app


client = TestClient(app)


def test_readiness_reports_configuration_and_database_health():
    response = client.get("/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["checks"] == {
        "configuration": "passed",
        "database": "passed",
    }


def test_requests_receive_correlation_id():
    response = client.get("/health", headers={"X-Request-ID": "manual-check-001"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "manual-check-001"


def test_invalid_production_configuration_is_reported():
    invalid = Settings(
        execution_mode="ai",
        ai_provider="openai",
        ai_api_key=None,
        environment="production",
    )

    assert invalid.validation_errors() == [
        "NEXUS_AI_API_KEY is required for OpenAI AI mode."
    ]
