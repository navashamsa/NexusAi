import re

from backend.models.incident import Incident
from backend.models.knowledge import KnowledgeDocument, KnowledgeSearchResult


_STOP_WORDS = {"a", "an", "and", "for", "from", "in", "of", "the", "to"}


class KnowledgeBase:
    """Deterministic local retrieval boundary for operational runbooks.

    The interface intentionally stays independent of the storage engine so a
    vector backend such as ChromaDB can be introduced without changing agents.
    """

    def __init__(self, documents: list[KnowledgeDocument] | None = None):
        self.documents = documents or self._default_documents()

    @staticmethod
    def _default_documents() -> list[KnowledgeDocument]:
        return [
            KnowledgeDocument(
                document_id="KB-HTTP-503",
                title="HTTP 503 service unavailable runbook",
                source="built-in-runbook/http-503",
                content="HTTP_503 means the service is unavailable. Check service health and dependencies, then restart the service if policy allows.",
                metadata={"error_code": "HTTP_503", "failure_type": "service_unavailable"},
            ),
            KnowledgeDocument(
                document_id="KB-HTTP-504",
                title="HTTP 504 timeout runbook",
                source="built-in-runbook/http-504",
                content="HTTP_504 indicates a request timeout. Check downstream latency and dependency health before performing a controlled retry.",
                metadata={"error_code": "HTTP_504", "failure_type": "request_timeout"},
            ),
            KnowledgeDocument(
                document_id="KB-HTTP-401",
                title="HTTP 401 authentication runbook",
                source="built-in-runbook/http-401",
                content="HTTP_401 indicates an authentication failure. Verify token expiry and refresh the authentication token before retrying.",
                metadata={"error_code": "HTTP_401", "failure_type": "token_expired"},
            ),
            KnowledgeDocument(
                document_id="KB-DB-CONNECTION",
                title="Database connection refusal runbook",
                source="built-in-runbook/database-connection",
                content="DB_CONNECTION_REFUSED means the service cannot connect to its database. Check database availability and reconnect safely.",
                metadata={"error_code": "DB_CONNECTION_REFUSED", "failure_type": "database_connection"},
            ),
            KnowledgeDocument(
                document_id="KB-HIGH-LATENCY",
                title="High latency diagnostic runbook",
                source="built-in-runbook/high-latency",
                content="HIGH_LATENCY indicates degraded response time. Run latency diagnostics and inspect downstream dependencies; diagnostics alone do not confirm recovery.",
                metadata={"error_code": "HIGH_LATENCY", "failure_type": "high_latency"},
            ),
            KnowledgeDocument(
                document_id="KB-UNKNOWN-ERROR",
                title="Unknown failure escalation runbook",
                source="built-in-runbook/unknown-error",
                content="Unknown failures require evidence gathering and human escalation. Do not execute an automated recovery action without a reliable classification.",
                metadata={"error_code": "UNKNOWN_ERROR", "failure_type": "unknown_error"},
            ),
        ]

    @staticmethod
    def _tokens(value: str) -> set[str]:
        return {
            token
            for token in re.findall(r"[a-z0-9_]+", value.lower())
            if token not in _STOP_WORDS
        }

    def search(self, query: str, top_k: int = 3) -> list[KnowledgeSearchResult]:
        if not query.strip() or top_k < 1:
            return []
        query_tokens = self._tokens(query)
        ranked: list[tuple[float, KnowledgeDocument]] = []
        for document in self.documents:
            searchable = " ".join(
                [document.title, document.content, document.source, *document.metadata.values()]
            )
            document_tokens = self._tokens(searchable)
            overlap = query_tokens & document_tokens
            score = len(overlap) / max(len(query_tokens), 1)
            if document.metadata.get("error_code", "").lower() in query.lower():
                score += 1.0
            if document.metadata.get("failure_type", "").lower() in query.lower():
                score += 0.5
            if score > 0:
                ranked.append((score, document))
        ranked.sort(key=lambda item: (-item[0], item[1].document_id))
        return [
            KnowledgeSearchResult(
                document_id=document.document_id,
                title=document.title,
                source=document.source,
                snippet=document.content,
                score=round(score, 4),
                metadata=document.metadata,
            )
            for score, document in ranked[:top_k]
        ]

    def get_context_for_incident(
        self, incident: Incident, top_k: int = 3
    ) -> list[KnowledgeSearchResult]:
        query = " ".join(
            value
            for value in (
                incident.failure_type,
                incident.error_code,
                incident.title,
                incident.description,
                incident.root_cause,
            )
            if value
        )
        return self.search(query, top_k)


knowledge_base = KnowledgeBase()
