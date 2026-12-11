from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ValidationResult(BaseModel):
    incident_id: str
    agent_id: str
    agent_name: str
    status: str = "completed"
    validation_status: str
    incident_status: str
    service_id: str
    service_status: str
    checks: dict = Field(default_factory=dict)
    message: str
    validated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
