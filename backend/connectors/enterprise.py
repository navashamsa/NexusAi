"""Provider-neutral service health connectors for the monitoring agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.models.event import OperationalEvent
from backend.models.service import EnterpriseService, ServiceStatus, ServiceType
from backend.security.secrets import SecretProvider, environment_secrets
from backend.simulator.enterprise import enterprise_simulator


class ConnectorError(RuntimeError):
    """Raised when a configured enterprise connector cannot be queried."""


class EnterpriseConnector(Protocol):
    """Read-only interface required by monitoring."""

    def get_services(self) -> list[EnterpriseService]: ...

    def get_events(self) -> list[OperationalEvent]: ...


@dataclass(frozen=True)
class SimulatorConnector:
    """Adapter preserving the deterministic competition demo behavior."""

    def get_services(self) -> list[EnterpriseService]:
        return enterprise_simulator.get_all_services()

    def get_events(self) -> list[OperationalEvent]:
        return enterprise_simulator.get_events()


class HttpHealthConnector:
    """Read service health snapshots from configured HTTP health endpoints."""

    def __init__(
        self,
        manifest: dict,
        timeout_seconds: float = 5.0,
        secret_provider: SecretProvider = environment_secrets,
    ):
        self._manifest = manifest
        self._timeout_seconds = timeout_seconds
        self._secret_provider = secret_provider

    def get_services(self) -> list[EnterpriseService]:
        services = []
        for service_id, config in self._manifest.items():
            try:
                payload = self._fetch(config["url"])
                services.append(
                    EnterpriseService(
                        service_id=service_id,
                        name=config["name"],
                        description=config.get("description", "External service"),
                        service_type=ServiceType(config.get("service_type", "api")),
                        status=ServiceStatus(payload["status"]),
                        response_time_ms=payload.get("response_time_ms", 0),
                        error_count=payload.get("error_count", 0),
                        restart_count=payload.get("restart_count", 0),
                        last_error=payload.get("last_error"),
                        last_checked=datetime.now(timezone.utc),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ConnectorError(
                    f"Invalid health response for service {service_id}."
                ) from exc
        return services

    def get_events(self) -> list[OperationalEvent]:
        return []

    def _fetch(self, url: str) -> dict:
        headers = {"Accept": "application/json"}
        config = next(
            item
            for item in self._manifest.values()
            if item.get("url") == url
        )
        secret_name = config.get("api_key_env")
        if secret_name:
            api_key = self._secret_provider.get(secret_name)
            if not api_key:
                raise ConnectorError(
                    f"Secret {secret_name} is not configured for the health endpoint."
                )
            headers["Authorization"] = f"Bearer {api_key}"
        request = Request(url, headers=headers)
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ConnectorError("Configured health endpoint could not be read.") from exc


def build_connector(
    mode: str,
    manifest_json: str,
    timeout_seconds: float,
) -> EnterpriseConnector:
    if mode == "demo":
        return SimulatorConnector()
    if mode != "http":
        raise ConnectorError(f"Unsupported connector mode: {mode}.")
    try:
        manifest = json.loads(manifest_json)
    except json.JSONDecodeError as exc:
        raise ConnectorError("NEXUS_CONNECTOR_MANIFEST must be valid JSON.") from exc
    if not isinstance(manifest, dict) or not manifest:
        raise ConnectorError("NEXUS_CONNECTOR_MANIFEST must define at least one service.")
    return HttpHealthConnector(manifest, timeout_seconds)
