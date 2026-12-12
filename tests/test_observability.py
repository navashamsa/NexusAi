from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_metrics_exposes_request_counter():
    response = client.get("/health")
    assert response.status_code == 200

    metrics_response = client.get("/metrics")

    assert metrics_response.status_code == 200
    assert "nexus_http_requests_total" in metrics_response.text
    assert 'route="/health"' in metrics_response.text


def test_metrics_exposes_duration_counter():
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "nexus_http_request_duration_ms_sum" in response.text
