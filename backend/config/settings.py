
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "NEXUS AI"
    app_version: str = "0.1.0"
    app_description: str = (
        "Autonomous Enterprise Operations Platform"
    )
    environment: str = "development"
    execution_mode: str = "demo"


settings = Settings()
