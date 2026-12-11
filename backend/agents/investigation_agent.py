import json
from typing import Any, Protocol

import httpx

from backend.config.settings import settings
from backend.models.incident import Incident
from backend.models.investigation import (
    InvestigationMode,
    InvestigationResult,
)
from backend.knowledge_base.retriever import knowledge_base
from backend.services.incident_registry import incident_registry


class InvestigationConfigurationError(RuntimeError):
    """Raised when AI investigation is requested without valid configuration."""


class InvestigationProvider(Protocol):
    def investigate(self, incident: Incident) -> dict[str, Any]: ...


DEMO_FINDINGS = {
    "HTTP_503": {
        "probable_root_cause": "The service is unavailable and cannot accept requests.",
        "confidence": 0.98,
        "recommended_action": "Restart the service.",
        "rationale": "The monitoring evidence reports HTTP_503 and a failed service state.",
    },
    "HTTP_504": {
        "probable_root_cause": "Requests are exceeding the service timeout threshold.",
        "confidence": 0.93,
        "recommended_action": "Perform a controlled retry after checking downstream latency.",
        "rationale": "The monitoring evidence reports HTTP_504 and a failed service state.",
    },
    "HTTP_401": {
        "probable_root_cause": "The service is using an expired authentication token.",
        "confidence": 0.97,
        "recommended_action": "Refresh the authentication token and retry the request.",
        "rationale": "The monitoring evidence reports HTTP_401 and an authentication failure.",
    },
    "DB_CONNECTION_REFUSED": {
        "probable_root_cause": "The service cannot establish a connection to its database.",
        "confidence": 0.96,
        "recommended_action": "Reconnect to the database after checking database availability.",
        "rationale": "The monitoring evidence reports a database connection refusal.",
    },
    "HIGH_LATENCY": {
        "probable_root_cause": "Service response latency has exceeded the configured threshold.",
        "confidence": 0.91,
        "recommended_action": "Run latency diagnostics and inspect downstream dependencies.",
        "rationale": "The monitoring evidence reports degraded status and HIGH_LATENCY.",
    },
}


class DemoInvestigator:
    provider_name = "deterministic-demo"

    def investigate(self, incident: Incident) -> dict[str, Any]:
        finding = DEMO_FINDINGS.get(incident.error_code or "")

        if finding is None:
            return {
                "probable_root_cause": "The failure could not be classified from the available evidence.",
                "confidence": 0.35,
                "recommended_action": "Escalate to human investigation; do not execute an automated recovery action.",
                "rationale": "No supported failure mapping matched the incident error code.",
                "uncertainty": "The available evidence is insufficient to identify a reliable root cause.",
            }

        return {
            **finding,
            "uncertainty": "This is a deterministic demo conclusion based on the simulator evidence.",
        }


class HttpAIInvestigator:
    def __init__(self, provider: str, api_url: str, model: str, api_key: str | None):
        self.provider = provider
        self.api_url = api_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def investigate(self, incident: Incident) -> dict[str, Any]:
        if self.provider == "openai" and not self.api_key:
            raise InvestigationConfigurationError(
                "AI mode requires NEXUS_AI_API_KEY or OPENAI_API_KEY."
            )

        prompt = (
            "Investigate this operational incident. Return only JSON with these keys: "
            "probable_root_cause, confidence, uncertainty, recommended_action, rationale. "
            "Do not claim certainty and do not execute any action.\n"
            f"Incident: {incident.model_dump_json()}"
        )
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        if self.provider == "ollama":
            payload = {
                "model": self.model,
                "stream": False,
                "format": "json",
                "messages": [{"role": "user", "content": prompt}],
            }
            try:
                response = httpx.post(
                    f"{self.api_url}/api/chat",
                    json=payload,
                    headers=headers,
                    timeout=30.0,
                )
                response.raise_for_status()
                content = response.json()["message"]["content"]
            except (httpx.HTTPError, KeyError, TypeError) as exc:
                raise InvestigationConfigurationError(
                    "Ollama AI investigation request failed."
                ) from exc
        else:
            payload = {
                "model": self.model,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            }
            try:
                response = httpx.post(
                    f"{self.api_url}/chat/completions",
                    json=payload,
                    headers=headers,
                    timeout=30.0,
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
            except (httpx.HTTPError, KeyError, TypeError) as exc:
                raise InvestigationConfigurationError(
                    "OpenAI-compatible AI investigation request failed."
                ) from exc

        try:
            result = json.loads(content)
        except (TypeError, json.JSONDecodeError) as exc:
            raise InvestigationConfigurationError(
                "AI provider returned invalid JSON."
            ) from exc

        required = {
            "probable_root_cause",
            "confidence",
            "uncertainty",
            "recommended_action",
            "rationale",
        }
        if not required.issubset(result):
            raise InvestigationConfigurationError(
                "AI provider response is missing required investigation fields."
            )

        return result


class InvestigationAgent:
    def __init__(
        self,
        ai_provider: InvestigationProvider | None = None,
        demo_investigator: DemoInvestigator | None = None,
    ):
        self.agent_id = "AGENT-002"
        self.agent_name = "Investigation Agent"
        self.demo_investigator = demo_investigator or DemoInvestigator()
        self.ai_provider = ai_provider

    def _get_ai_provider(self) -> InvestigationProvider:
        if self.ai_provider is not None:
            return self.ai_provider

        return HttpAIInvestigator(
            provider=settings.ai_provider,
            api_url=settings.ai_api_url,
            model=settings.ai_model,
            api_key=settings.ai_api_key,
        )

    def investigate(
        self,
        incident: Incident,
        mode: InvestigationMode | None = None,
    ) -> InvestigationResult:
        selected_mode = mode or InvestigationMode(settings.execution_mode)
        knowledge_context = knowledge_base.get_context_for_incident(incident)

        if selected_mode == InvestigationMode.DEMO:
            finding = self.demo_investigator.investigate(incident)
            provider = self.demo_investigator.provider_name
        else:
            provider_instance = self._get_ai_provider()
            enriched_incident = incident.model_copy(
                update={
                    "evidence": {
                        **incident.evidence,
                        "knowledge_context": [
                            context.model_dump() for context in knowledge_context
                        ],
                    }
                }
            )
            finding = provider_instance.investigate(enriched_incident)
            provider = getattr(provider_instance, "provider", "configured-ai")

        result = InvestigationResult(
            incident_id=incident.incident_id,
            mode=selected_mode,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            provider=provider,
            evidence_summary={
                "failure_type": incident.failure_type,
                "error_code": incident.error_code,
                "severity": incident.severity.value,
                "source_event_id": incident.source_event_id,
            },
            knowledge_context=[context.model_dump() for context in knowledge_context],
            knowledge_sources=[context.source for context in knowledge_context],
            **finding,
        )

        incident_registry.update_investigation(result)
        return result


investigation_agent = InvestigationAgent()
