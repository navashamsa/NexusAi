from dataclasses import replace

import pytest

from backend.config.settings import settings
from backend.connectors.enterprise import (
    ConnectorError,
    HttpHealthConnector,
    SimulatorConnector,
    build_connector,
)


def test_demo_connector_reads_simulator_services():
    services = SimulatorConnector().get_services()

    assert len(services) == 4
    assert services[0].service_id == "SVC-001"


def test_http_connector_maps_health_payload(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"status":"healthy","response_time_ms":42}'

    monkeypatch.setattr(
        "backend.connectors.enterprise.urlopen",
        lambda request, timeout: Response(),
    )
    connector = HttpHealthConnector(
        {
            "SVC-EXT": {
                "url": "https://example.test/health",
                "name": "External API",
            }
        }
    )

    service = connector.get_services()[0]

    assert service.status.value == "healthy"
    assert service.response_time_ms == 42


def test_http_connector_uses_external_secret_provider(monkeypatch):
    captured = {}

    class SecretFixture:
        def get(self, name):
            assert name == "EXTERNAL_API_KEY"
            return "secret-value"

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"status":"healthy"}'

    def fake_urlopen(request, timeout):
        captured["authorization"] = request.get_header("Authorization")
        return Response()

    monkeypatch.setattr("backend.connectors.enterprise.urlopen", fake_urlopen)
    connector = HttpHealthConnector(
        {
            "SVC-EXT": {
                "url": "https://example.test/health",
                "name": "External API",
                "api_key_env": "EXTERNAL_API_KEY",
            }
        },
        secret_provider=SecretFixture(),
    )

    connector.get_services()

    assert captured["authorization"] == "Bearer secret-value"


def test_http_connector_rejects_invalid_health_payload(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"status":"not-a-service-status"}'

    monkeypatch.setattr(
        "backend.connectors.enterprise.urlopen",
        lambda request, timeout: Response(),
    )
    connector = HttpHealthConnector(
        {"SVC-EXT": {"url": "https://example.test/health", "name": "External API"}}
    )

    with pytest.raises(ConnectorError):
        connector.get_services()


def test_settings_validate_http_connector_manifest():
    secure_settings = replace(settings, connector_mode="http", connector_manifest="")

    assert "NEXUS_CONNECTOR_MANIFEST is required for HTTP connectors." in (
        secure_settings.validation_errors()
    )


def test_build_connector_rejects_invalid_mode():
    with pytest.raises(ConnectorError):
        build_connector("invalid", "", 5)
