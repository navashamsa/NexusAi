
from enum import Enum

from pydantic import BaseModel


class FailureType(str, Enum):
    SERVICE_UNAVAILABLE = "service_unavailable"
    REQUEST_TIMEOUT = "request_timeout"
    TOKEN_EXPIRED = "token_expired"
    DATABASE_CONNECTION = "database_connection"
    HIGH_LATENCY = "high_latency"
    UNKNOWN_ERROR = "unknown_error"


class FailureRequest(BaseModel):
    failure_type: FailureType
