from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from typing import Callable

from fastapi import Header, HTTPException, status

from backend.config.settings import settings


@dataclass(frozen=True)
class Principal:
    role: str
    subject: str


def authenticate_api_key(
    api_key: str | None,
    configured_settings=None,
) -> Principal:
    configured_settings = configured_settings or settings
    if not configured_settings.auth_enabled:
        return Principal(role="anonymous", subject="local-demo")

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    presented_hash = sha256(api_key.encode("utf-8")).hexdigest()
    for role, configured_key in (
        ("operator", configured_settings.operator_api_key),
        ("approver", configured_settings.approver_api_key),
    ):
        if configured_key and compare_digest(
            presented_hash,
            sha256(configured_key.encode("utf-8")).hexdigest(),
        ):
            return Principal(role=role, subject=f"{role}-api-client")

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="The supplied API key is not authorized.",
    )


def require_role(required_role: str) -> Callable:
    def dependency(x_api_key: str | None = Header(default=None)) -> Principal:
        principal = authenticate_api_key(x_api_key)
        if principal.role == "anonymous" or principal.role == required_role:
            return principal
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"The {required_role} role is required for this operation.",
        )

    return dependency


operator_required = require_role("operator")
approver_required = require_role("approver")
