from fastapi.testclient import TestClient

from backend.knowledge_base.retriever import KnowledgeBase
from backend.main import app
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator


client = TestClient(app)


def setup_function():
    enterprise_simulator.reset()
    incident_registry.reset()


def teardown_function():
    enterprise_simulator.reset()
    incident_registry.reset()


def test_search_prioritizes_matching_error_code():
    results = KnowledgeBase().search("HTTP_503 service unavailable")
    assert results
    assert results[0].document_id == "KB-HTTP-503"
    assert results[0].metadata["error_code"] == "HTTP_503"


def test_search_is_empty_for_unrelated_query():
    assert KnowledgeBase().search("payroll holiday calendar") == []


def test_tfidf_mode_prioritizes_semantically_related_runbook_terms():
    results = KnowledgeBase(mode="tfidf").search("database cannot connect", top_k=1)

    assert results[0].document_id == "KB-DB-CONNECTION"


def test_tfidf_mode_preserves_empty_unrelated_results():
    assert KnowledgeBase(mode="tfidf").search("payroll holiday calendar") == []


def test_knowledge_search_endpoint():
    response = client.get("/knowledge/search", params={"q": "HIGH_LATENCY", "top_k": 1})
    assert response.status_code == 200
    assert response.json()["results"][0]["document_id"] == "KB-HIGH-LATENCY"


def test_incident_knowledge_endpoint_and_investigation_sources():
    injected = client.post(
        "/services/SVC-001/inject-failure",
        json={"failure_type": "service_unavailable"},
    )
    assert injected.status_code == 200
    scan = client.post("/agents/monitoring/scan")
    incident_id = scan.json()["incidents"][0]["incident_id"]

    knowledge = client.get(f"/incidents/{incident_id}/knowledge")
    assert knowledge.status_code == 200
    assert knowledge.json()["results"][0]["document_id"] == "KB-HTTP-503"

    investigation = client.post(
        f"/incidents/{incident_id}/investigate", json={"mode": "demo"}
    )
    assert investigation.status_code == 200
    assert "built-in-runbook/http-503" in investigation.json()["knowledge_sources"]


def test_invalid_incident_knowledge_id():
    response = client.get("/incidents/INC-INVALID/knowledge")
    assert response.status_code == 404
