
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class IncidentStatus(str, Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    AWAITING_APPROVAL = "awaiting_approval"
    RECOVERING = "recovering"
    VALIDATING = "validating"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class IncidentSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Incident(BaseModel):
    incident_id: str = Field(
        default_factory=lambda: f"INC-{uuid4().hex.upper()}"
    )

    service_id: str
    service_name: str

    title: str
    description: str

    severity: IncidentSeverity
    status: IncidentStatus = IncidentStatus.OPEN

    source_event_id: str | None = None
    failure_type: str | None = None
    error_code: str | None = None

    detected_by: str = "Monitoring Agent"

    root_cause: str | None = None
    recommended_action: str | None = None
    recovery_action: str | None = None

    investigation_mode: str | None = None
    investigation_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
    investigation_uncertainty: str | None = None
    investigation_rationale: str | None = None
    investigator_provider: str | None = None
    investigated_at: datetime | None = None

    recovery_outcome: str | None = None
    recovery_attempts: int = Field(default=0, ge=0)
    recovery_executed_at: datetime | None = None

    validation_status: str | None = None
    validation_message: str | None = None
    validation_checks: dict = Field(default_factory=dict)
    validated_at: datetime | None = None

    approval_id: str | None = None
    approval_action: str | None = None
    approval_status: str | None = None
    approval_approver: str | None = None
    approval_reason: str | None = None
    approval_requested_at: datetime | None = None
    approval_decided_at: datetime | None = None

    evidence: dict = Field(default_factory=dict)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    resolved_at: datetime | None = None
