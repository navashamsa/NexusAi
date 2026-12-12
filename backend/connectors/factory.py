"""Runtime connector selection."""

from backend.config.settings import settings
from backend.connectors.enterprise import EnterpriseConnector, build_connector


def get_monitoring_connector() -> EnterpriseConnector:
    return build_connector(
        settings.connector_mode,
        settings.connector_manifest,
        settings.connector_timeout_seconds,
    )
