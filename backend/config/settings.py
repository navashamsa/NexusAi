
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    app_name: str = "NEXUS AI"
    app_version: str = "0.1.0"
    app_description: str = (
        "Autonomous Enterprise Operations Platform"
    )
    environment: str = "development"
    execution_mode: str = os.getenv("NEXUS_EXECUTION_MODE", "demo").lower()
    ai_provider: str = os.getenv("NEXUS_AI_PROVIDER", "openai").lower()
    ai_api_url: str = os.getenv(
        "NEXUS_AI_API_URL",
        "https://api.openai.com/v1",
    )
    ai_model: str = os.getenv("NEXUS_AI_MODEL", "gpt-4o-mini")
    ai_api_key: str | None = os.getenv(
        "NEXUS_AI_API_KEY",
        os.getenv("OPENAI_API_KEY"),
    )
    database_path: str = os.getenv(
        "NEXUS_DATABASE_PATH",
        "data/nexus_ai.db",
    )


settings = Settings()
