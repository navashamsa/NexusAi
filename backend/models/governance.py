from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from backend.models.recovery import RecoveryAction


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ApprovalRequestBody(BaseModel):
    action: RecoveryAction | None = None


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    approver: str = Field(min_length=1)
    reason: str | None = None


class ApprovalRecord(BaseModel):
    approval_id: str = Field(
        default_factory=lambda: f"APR-{uuid4().hex.upper()}"
    )
    incident_id: str
    action: RecoveryAction
    status: ApprovalStatus = ApprovalStatus.PENDING
    requested_by: str = "Governance Agent"
    approver: str | None = None
    reason: str | None = None
    requested_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    decided_at: datetime | None = None


class GovernanceResult(BaseModel):
    incident_id: str
    agent_id: str
    agent_name: str
    status: str = "completed"
    approval: dict[str, Any]
    incident_status: str
    message: str
    processed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
