
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class EventSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class EventType(str, Enum):
    FAILURE_INJECTED = "failure_injected"
    SERVICE_RESTARTED = "service_restarted"
    RECOVERY_EXECUTED = "recovery_executed"
    SIMULATOR_RESET = "simulator_reset"


class OperationalEvent(BaseModel):
    event_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    service_id: str | None = None
    event_type: EventType
    severity: EventSeverity
    message: str

    details: dict = Field(default_factory=dict)

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
