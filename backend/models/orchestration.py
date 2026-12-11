from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from backend.models.investigation import InvestigationMode


class OrchestrationRequest(BaseModel):
    incident_id: str | None = None
    mode: InvestigationMode | None = None


class OrchestrationResult(BaseModel):
    orchestration_id: str
    agent_id: str
    agent_name: str
    status: str
    incident_id: str | None = None
    incident_status: str | None = None
    stages: list[str] = Field(default_factory=list)
    scan: dict[str, Any] = Field(default_factory=dict)
    investigation: dict[str, Any] | None = None
    recovery: dict[str, Any] | None = None
    validation: dict[str, Any] | None = None
    governance: dict[str, Any] | None = None
    message: str
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    completed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
