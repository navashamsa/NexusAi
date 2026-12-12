from dataclasses import replace

from fastapi.testclient import TestClient

from backend.config.settings import settings
from backend.main import app
from backend.security.rate_limit import request_rate_limiter
import backend.main as main_module


client = TestClient(app)


def test_rate_limit_blocks_configured_operational_mutations(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "settings",
        replace(settings, rate_limit_enabled=True, rate_limit_requests=1),
    )
    request_rate_limiter.reset()

    first = client.post("/simulator/reset")
    second = client.post("/simulator/reset")

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["Retry-After"]
    assert second.json() == {"detail": "Rate limit exceeded."}


def test_rate_limit_does_not_block_reads_or_unlisted_mutations(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "settings",
        replace(settings, rate_limit_enabled=True, rate_limit_requests=1),
    )
    request_rate_limiter.reset()

    assert client.get("/health").status_code == 200
    assert client.post("/services/SVC-001/restart").status_code == 200
    assert client.post("/services/SVC-001/restart").status_code == 200
