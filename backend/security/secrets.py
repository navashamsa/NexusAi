"""Provider-neutral secret access boundary."""

import os
from typing import Protocol


class SecretProvider(Protocol):
    """Minimal interface a vault-backed provider must implement."""

    def get(self, name: str) -> str | None: ...


class EnvironmentSecretProvider:
    """Reads secrets from environment variables without logging their values."""

    def get(self, name: str) -> str | None:
        return os.getenv(name)


environment_secrets = EnvironmentSecretProvider()
