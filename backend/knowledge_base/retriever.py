import re
from collections import Counter
from math import log, sqrt

from backend.models.incident import Incident
from backend.models.knowledge import KnowledgeDocument, KnowledgeSearchResult
from backend.config.settings import settings


_STOP_WORDS = {"a", "an", "and", "for", "from", "in", "of", "the", "to"}


class KnowledgeBase:
    """Deterministic local retrieval boundary for operational runbooks.

    The interface intentionally stays independent of the storage engine so a
    The default lexical mode is deterministic and demo-friendly. The optional
    TF-IDF mode provides a dependency-free vector retrieval baseline while
    preserving the same agent-facing result contract.
    """

    def __init__(
        self,
        documents: list[KnowledgeDocument] | None = None,
        mode: str = "lexical",
    ):
        self.documents = documents or self._default_documents()
        self.mode = mode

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
        if self.mode == "tfidf":
            return self._vector_search(query, top_k)
        return self._lexical_search(query, top_k)

    def _lexical_search(
        self, query: str, top_k: int
    ) -> list[KnowledgeSearchResult]:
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
        return self._results(ranked[:top_k])

    def _vector_search(
        self, query: str, top_k: int
    ) -> list[KnowledgeSearchResult]:
        query_tokens = self._tokens(query)
        document_tokens = [
            self._tokens(
                " ".join(
                    [
                        document.title,
                        document.content,
                        document.source,
                        *document.metadata.values(),
                    ]
                )
            )
            for document in self.documents
        ]
        document_frequency = Counter(
            token for tokens in document_tokens for token in set(tokens)
        )
        document_count = len(self.documents)

        def weight(token: str, tokens: set[str]) -> float:
            term_frequency = 1 + tokens.__contains__(token)
            inverse_frequency = 1 + log(
                (document_count + 1) / (document_frequency[token] + 1)
            )
            return term_frequency * inverse_frequency

        query_vector = {token: weight(token, query_tokens) for token in query_tokens}
        query_norm = sqrt(sum(value * value for value in query_vector.values()))
        ranked: list[tuple[float, KnowledgeDocument]] = []
        for document, tokens in zip(self.documents, document_tokens):
            if not query_vector:
                continue
            dot_product = sum(
                query_vector[token] * weight(token, tokens)
                for token in query_vector
                if token in tokens
            )
            document_norm = sqrt(sum(weight(token, tokens) ** 2 for token in tokens))
            if dot_product == 0 or document_norm == 0 or query_norm == 0:
                continue
            score = dot_product / (query_norm * document_norm)
            if document.metadata.get("error_code", "").lower() in query.lower():
                score += 1.0
            if document.metadata.get("failure_type", "").lower() in query.lower():
                score += 0.5
            ranked.append((score, document))
        ranked.sort(key=lambda item: (-item[0], item[1].document_id))
        return self._results(ranked[:top_k])

    @staticmethod
    def _results(
        ranked: list[tuple[float, KnowledgeDocument]]
    ) -> list[KnowledgeSearchResult]:
        return [
            KnowledgeSearchResult(
                document_id=document.document_id,
                title=document.title,
                source=document.source,
                snippet=document.content,
                score=round(score, 4),
                metadata=document.metadata,
            )
            for score, document in ranked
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


knowledge_base = KnowledgeBase(mode=settings.knowledge_mode)
