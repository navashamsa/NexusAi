
from backend.models.failure import FailureType
from backend.models.service import ServiceStatus
from backend.models.event import EventSeverity


FAILURE_DEFINITIONS = {
    FailureType.SERVICE_UNAVAILABLE: {
        "code": "HTTP_503",
        "message": "Service unavailable",
        "status": ServiceStatus.FAILED,
        "response_time_ms": 0,
        "severity": EventSeverity.CRITICAL,
    },

    FailureType.REQUEST_TIMEOUT: {
        "code": "HTTP_504",
        "message": "Request timed out",
        "status": ServiceStatus.FAILED,
        "response_time_ms": 30000,
        "severity": EventSeverity.ERROR,
    },

    FailureType.TOKEN_EXPIRED: {
        "code": "HTTP_401",
        "message": "Authentication token expired",
        "status": ServiceStatus.FAILED,
        "response_time_ms": 50,
        "severity": EventSeverity.ERROR,
    },

    FailureType.DATABASE_CONNECTION: {
        "code": "DB_CONNECTION_REFUSED",
        "message": "Database connection refused",
        "status": ServiceStatus.FAILED,
        "response_time_ms": 0,
        "severity": EventSeverity.CRITICAL,
    },

    FailureType.HIGH_LATENCY: {
        "code": "HIGH_LATENCY",
        "message": "Response time threshold exceeded",
        "status": ServiceStatus.DEGRADED,
        "response_time_ms": 10000,
        "severity": EventSeverity.WARNING,
    },

    FailureType.UNKNOWN_ERROR: {
        "code": "UNKNOWN_ERROR",
        "message": "Unexpected system failure",
        "status": ServiceStatus.FAILED,
        "response_time_ms": 0,
        "severity": EventSeverity.ERROR,
    },
}


def get_failure_definition(failure_type: FailureType):
    return FAILURE_DEFINITIONS[failure_type].copy()


def get_supported_failures():
    return [
        {
            "failure_type": failure_type.value,
            "error_code": definition["code"],
            "description": definition["message"],
            "severity": definition["severity"],
        }
        for failure_type, definition
        in FAILURE_DEFINITIONS.items()
    ]
