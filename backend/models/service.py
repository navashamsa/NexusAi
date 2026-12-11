
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class ServiceStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    RECOVERING = "recovering"


class ServiceType(str, Enum):
    API = "api"
    DATABASE = "database"
    APPLICATION = "application"
    INTEGRATION = "integration"


class EnterpriseService(BaseModel):
    service_id: str
    name: str
    description: str
    service_type: ServiceType
    status: ServiceStatus = ServiceStatus.HEALTHY
    response_time_ms: int = Field(default=100, ge=0)
    error_count: int = Field(default=0, ge=0)
    restart_count: int = Field(default=0, ge=0)
    last_error: str | None = None

    last_checked: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
