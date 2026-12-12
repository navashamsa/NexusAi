from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_trace_id_is_generated_and_returned():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["X-Trace-ID"]
    assert response.headers["X-Request-ID"]


def test_trace_id_is_propagated():
    response = client.get(
        "/health",
        headers={"X-Trace-ID": "trace-demo-123", "X-Request-ID": "request-demo-123"},
    )

    assert response.headers["X-Trace-ID"] == "trace-demo-123"
    assert response.headers["X-Request-ID"] == "request-demo-123"
