
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    app_name: str = "NEXUS AI"
    app_version: str = "0.1.0"
    app_description: str = (
        "Autonomous Enterprise Operations Platform"
    )
    environment: str = os.getenv("NEXUS_ENVIRONMENT", "development").lower()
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
    log_level: str = os.getenv("NEXUS_LOG_LEVEL", "INFO").upper()
    auth_enabled: bool = os.getenv("NEXUS_AUTH_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    operator_api_key: str | None = os.getenv("NEXUS_OPERATOR_API_KEY")
    approver_api_key: str | None = os.getenv("NEXUS_APPROVER_API_KEY")
    connector_mode: str = os.getenv("NEXUS_CONNECTOR_MODE", "demo").lower()
    connector_manifest: str = os.getenv("NEXUS_CONNECTOR_MANIFEST", "")
    connector_timeout_seconds: float = float(
        os.getenv("NEXUS_CONNECTOR_TIMEOUT_SECONDS", "5")
    )
    knowledge_mode: str = os.getenv("NEXUS_KNOWLEDGE_MODE", "lexical").lower()
    alert_webhook_url: str | None = os.getenv("NEXUS_ALERT_WEBHOOK_URL") or None
    alert_webhook_timeout_seconds: float = float(
        os.getenv("NEXUS_ALERT_WEBHOOK_TIMEOUT_SECONDS", "5")
    )
    rate_limit_enabled: bool = os.getenv(
        "NEXUS_RATE_LIMIT_ENABLED", "false"
    ).lower() in {"1", "true", "yes"}
    rate_limit_requests: int = int(
        os.getenv("NEXUS_RATE_LIMIT_REQUESTS", "60")
    )
    rate_limit_window_seconds: float = float(
        os.getenv("NEXUS_RATE_LIMIT_WINDOW_SECONDS", "60")
    )

    def validation_errors(self) -> list[str]:
        errors = []
        if self.environment not in {"development", "staging", "production"}:
            errors.append("NEXUS_ENVIRONMENT must be development, staging or production.")
        if self.execution_mode not in {"demo", "ai"}:
            errors.append("NEXUS_EXECUTION_MODE must be demo or ai.")
        if self.ai_provider not in {"openai", "ollama"}:
            errors.append("NEXUS_AI_PROVIDER must be openai or ollama.")
        if self.execution_mode == "ai" and self.ai_provider == "openai" and not self.ai_api_key:
            errors.append("NEXUS_AI_API_KEY is required for OpenAI AI mode.")
        if not self.database_path:
            errors.append("NEXUS_DATABASE_PATH must not be empty.")
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            errors.append("NEXUS_LOG_LEVEL must be a standard logging level.")
        if self.auth_enabled:
            if not self.operator_api_key:
                errors.append("NEXUS_OPERATOR_API_KEY is required when authentication is enabled.")
            if not self.approver_api_key:
                errors.append("NEXUS_APPROVER_API_KEY is required when authentication is enabled.")
            if self.operator_api_key and self.operator_api_key == self.approver_api_key:
                errors.append("Operator and approver API keys must be different.")
        if self.connector_mode not in {"demo", "http"}:
            errors.append("NEXUS_CONNECTOR_MODE must be demo or http.")
        if self.connector_timeout_seconds <= 0:
            errors.append("NEXUS_CONNECTOR_TIMEOUT_SECONDS must be greater than zero.")
        if self.connector_mode == "http" and not self.connector_manifest:
            errors.append("NEXUS_CONNECTOR_MANIFEST is required for HTTP connectors.")
        if self.knowledge_mode not in {"lexical", "tfidf"}:
            errors.append("NEXUS_KNOWLEDGE_MODE must be lexical or tfidf.")
        if self.alert_webhook_timeout_seconds <= 0:
            errors.append("NEXUS_ALERT_WEBHOOK_TIMEOUT_SECONDS must be greater than zero.")
        if self.rate_limit_requests <= 0:
            errors.append("NEXUS_RATE_LIMIT_REQUESTS must be greater than zero.")
        if self.rate_limit_window_seconds <= 0:
            errors.append("NEXUS_RATE_LIMIT_WINDOW_SECONDS must be greater than zero.")
        return errors


settings = Settings()
