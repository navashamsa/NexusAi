from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class RecoveryAction(str, Enum):
    RESTART_SERVICE = "restart_service"
    CONTROLLED_RETRY = "controlled_retry"
    REFRESH_TOKEN = "refresh_token"
    RECONNECT_DATABASE = "reconnect_database"
    RUN_LATENCY_DIAGNOSTICS = "run_latency_diagnostics"
    ESCALATE_HUMAN = "escalate_human"


class RecoveryRequest(BaseModel):
    action: RecoveryAction | None = None


class RecoveryResult(BaseModel):
    incident_id: str
    action: RecoveryAction
    agent_id: str
    agent_name: str
    status: str = "completed"
    incident_status: str
    executed: bool
    message: str
    service_id: str
    service_status: str
    event_id: str | None = None
    executed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
