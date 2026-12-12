from dataclasses import replace

from fastapi.testclient import TestClient

from backend.config.settings import settings
from backend.main import app
import backend.security.auth as auth_module


client = TestClient(app)


def test_demo_mode_preserves_local_unauthenticated_access():
    response = client.get("/health")

    assert response.status_code == 200


def test_enabled_auth_requires_operator_key(monkeypatch):
    secure_settings = replace(
        settings,
        auth_enabled=True,
        operator_api_key="operator-secret",
        approver_api_key="approver-secret",
    )
    monkeypatch.setattr(auth_module, "settings", secure_settings)

    missing = client.post("/simulator/reset")
    assert missing.status_code == 401

    invalid = client.post(
        "/simulator/reset",
        headers={"X-API-Key": "wrong-secret"},
    )
    assert invalid.status_code == 403

    authorized = client.post(
        "/simulator/reset",
        headers={"X-API-Key": "operator-secret"},
    )
    assert authorized.status_code == 200


def test_approval_decision_requires_approver_role(monkeypatch):
    secure_settings = replace(
        settings,
        auth_enabled=True,
        operator_api_key="operator-secret",
        approver_api_key="approver-secret",
    )
    monkeypatch.setattr(auth_module, "settings", secure_settings)

    operator_response = client.post(
        "/incidents/INC-UNKNOWN/approval",
        headers={"X-API-Key": "operator-secret"},
        json={"approved": True, "approver": "operator"},
    )
    assert operator_response.status_code == 403

    approver_response = client.post(
        "/incidents/INC-UNKNOWN/approval",
        headers={"X-API-Key": "approver-secret"},
        json={"approved": True, "approver": "approver"},
    )
    assert approver_response.status_code == 404
