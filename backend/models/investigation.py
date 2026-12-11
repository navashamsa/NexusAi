from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class InvestigationMode(str, Enum):
    DEMO = "demo"
    AI = "ai"


class InvestigationRequest(BaseModel):
    mode: InvestigationMode | None = None


class InvestigationResult(BaseModel):
    incident_id: str
    mode: InvestigationMode
    agent_id: str
    agent_name: str
    status: str = "completed"
    probable_root_cause: str
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainty: str
    recommended_action: str
    rationale: str
    evidence_summary: dict = Field(default_factory=dict)
    knowledge_context: list[dict] = Field(default_factory=list)
    knowledge_sources: list[str] = Field(default_factory=list)
    provider: str | None = None
    investigated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
