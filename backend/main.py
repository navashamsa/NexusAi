
from datetime import datetime, timezone
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from backend.config.settings import settings

from fastapi import HTTPException, Query

from backend.simulator.enterprise import enterprise_simulator


from backend.models.failure import FailureRequest
from backend.models.investigation import InvestigationRequest
from backend.models.recovery import RecoveryRequest
from backend.models.orchestration import OrchestrationRequest
from backend.models.governance import (
    ApprovalDecisionRequest,
    ApprovalRequestBody,
)
from backend.agents.investigation_agent import (
    InvestigationConfigurationError,
    investigation_agent,
)
from backend.agents.recovery_agent import (
    RecoveryActionError,
    RecoveryPreconditionError,
    recovery_agent,
)
from backend.agents.validation_agent import (
    ValidationPreconditionError,
    validation_agent,
)

from backend.simulator.failure_engine import (
    get_supported_failures,
)

from backend.agents.monitoring_agent import monitoring_agent
from backend.orchestration.orchestrator import (
    OrchestrationIncidentError,
    multi_agent_orchestrator,
)
from backend.governance.governance_service import (
    GovernancePreconditionError,
    governance_service,
)

from backend.services.incident_registry import incident_registry
from backend.knowledge_base.retriever import knowledge_base
from backend.database.sqlite_store import database_store
from backend.security.auth import Principal, approver_required, operator_required
from backend.connectors.factory import get_monitoring_connector
from backend.connectors.enterprise import ConnectorError
from backend.observability.metrics import request_metrics
from backend.observability.tracing import clear_trace, start_trace
from backend.security.rate_limit import request_rate_limiter


logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))
logger = logging.getLogger("nexus_ai.api")


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version
)


RATE_LIMITED_MUTATIONS = {
    "/simulator/reset",
    "/agents/monitoring/scan",
}


def _rate_limit_key(request: Request) -> str:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        from hashlib import sha256

        return f"api:{sha256(api_key.encode('utf-8')).hexdigest()}"
    return f"client:{request.client.host if request.client else 'unknown'}"


@app.middleware("http")
async def operational_rate_limit(request: Request, call_next):
    if (
        settings.rate_limit_enabled
        and request.method == "POST"
        and request.url.path in RATE_LIMITED_MUTATIONS
    ):
        allowed, retry_after = request_rate_limiter.allow(
            _rate_limit_key(request),
            settings.rate_limit_requests,
            settings.rate_limit_window_seconds,
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded."},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)


@app.middleware("http")
async def request_observability(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid4().hex
    trace = start_trace(request.headers.get("X-Trace-ID"), request_id)
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        route = getattr(request.scope.get("route"), "path", request.url.path)
        request_metrics.record(request.method, route, 500, (perf_counter() - started) * 1000)
        logger.exception(
            "request_failed method=%s path=%s request_id=%s trace_id=%s",
            request.method,
            request.url.path,
            request_id,
            trace.trace_id,
        )
        clear_trace()
        raise
    duration_ms = round((perf_counter() - started) * 1000, 2)
    route = getattr(request.scope.get("route"), "path", request.url.path)
    request_metrics.record(request.method, route, response.status_code, duration_ms)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Trace-ID"] = trace.trace_id
    logger.info(
        "request_completed method=%s path=%s status=%s duration_ms=%s request_id=%s trace_id=%s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        request_id,
        trace.trace_id,
    )
    clear_trace()
    return response


@app.get("/metrics", tags=["System"], response_class=PlainTextResponse)
def metrics():
    return request_metrics.render_prometheus()


@app.get("/", tags=["System"])
def root():
    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "description": settings.app_description,
        "status": "running",
        "execution_mode": settings.execution_mode
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/ready", tags=["System"])
def readiness_check():
    configuration_errors = settings.validation_errors()
    database_ready = False
    try:
        database_ready = database_store.check_health()
    except Exception:
        logger.exception("readiness_database_check_failed")

    ready = not configuration_errors and database_ready
    payload = {
        "status": "ready" if ready else "not_ready",
        "application": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "checks": {
            "configuration": "passed" if not configuration_errors else "failed",
            "database": "passed" if database_ready else "failed",
        },
    }
    if configuration_errors:
        payload["configuration_errors"] = configuration_errors
    if not ready:
        return JSONResponse(status_code=503, content=payload)
    return payload


@app.get("/connectors/status", tags=["System"])
def connector_status():
    try:
        connector = get_monitoring_connector()
        services = connector.get_services()
        return {
            "mode": settings.connector_mode,
            "status": "available",
            "services_available": len(services),
        }
    except ConnectorError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/agents", tags=["Agents"])
def get_agents():
    return {
        "total_agents": 6,
        "agents": [
            {
                "id": "AGENT-001",
                "name": "Monitoring Agent",
                "responsibility": "Detect operational failures",
                "status": "available"
            },
            {
                "id": "AGENT-002",
                "name": "Investigation Agent",
                "responsibility": "Identify root causes",
                "status": "available"
            },
            {
                "id": "AGENT-003",
                "name": "Recovery Agent",
                "responsibility": "Execute corrective actions",
                "status": "available"
            },
            {
                "id": "AGENT-004",
                "name": "Validation Agent",
                "responsibility": "Validate system recovery",
                "status": "available"
            },
            {
                "id": "AGENT-005",
                "name": "Multi-Agent Orchestrator",
                "responsibility": "Coordinate the incident lifecycle",
                "status": "available"
            },
            {
                "id": "AGENT-006",
                "name": "Governance Agent",
                "responsibility": "Enforce recovery approval policy",
                "status": "available"
            }
        ]
    }

@app.get("/services", tags=["Enterprise Simulator"])
def get_services():
    return {
        "total_services": len(
            enterprise_simulator.get_all_services()
        ),
        "services": enterprise_simulator.get_all_services()
    }


@app.get(
    "/services/summary",
    tags=["Enterprise Simulator"]
)
def get_service_summary():
    return enterprise_simulator.get_summary()


@app.get(
    "/services/{service_id}",
    tags=["Enterprise Simulator"]
)
def get_service(service_id: str):
    service = enterprise_simulator.get_service(service_id)

    if service is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service {service_id} not found"
        )

    return service




@app.get("/failures/types", tags=["Failure Engine"])
def get_failure_types():
    return {
        "failures": get_supported_failures()
    }


@app.post(
    "/services/{service_id}/inject-failure",
    tags=["Failure Engine"]
)
def inject_failure(
    service_id: str,
    request: FailureRequest,
    _principal: Principal = Depends(operator_required),
):
    result = enterprise_simulator.inject_failure(
        service_id,
        request.failure_type
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service {service_id} not found"
        )

    return result


@app.post(
    "/services/{service_id}/restart",
    tags=["Recovery"]
)
def restart_service(
    service_id: str,
    _principal: Principal = Depends(operator_required),
):
    result = enterprise_simulator.restart_service(
        service_id
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service {service_id} not found"
        )

    return result


@app.get("/events", tags=["Operational Events"])
def get_events():
    events = enterprise_simulator.get_events()

    return {
        "total_events": len(events),
        "events": events
    }


@app.post("/simulator/reset", tags=["Enterprise Simulator"])
def reset_simulator(_principal: Principal = Depends(operator_required)):
    result = enterprise_simulator.reset()
    incident_registry.reset()
    governance_service.reset()

    return result


@app.post(
    "/agents/monitoring/scan",
    tags=["Monitoring Agent"]
)
def run_monitoring_agent(_principal: Principal = Depends(operator_required)):
    return monitoring_agent.scan()


@app.get("/incidents", tags=["Incidents"])
def get_incidents():
    incidents = incident_registry.get_all_incidents()

    return {
        "total_incidents": len(incidents),
        "incidents": incidents
    }


@app.get("/knowledge/search", tags=["Knowledge Base"])
def search_knowledge(
    q: str = Query(min_length=1),
    top_k: int = Query(default=3, ge=1, le=10),
):
    results = knowledge_base.search(q, top_k)
    return {
        "query": q,
        "total_results": len(results),
        "results": results,
    }


@app.get("/incidents/{incident_id}/knowledge", tags=["Knowledge Base"])
def get_incident_knowledge(incident_id: str):
    incident = incident_registry.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    results = knowledge_base.get_context_for_incident(incident)
    return {
        "incident_id": incident_id,
        "total_results": len(results),
        "results": results,
    }


@app.get("/incidents/summary", tags=["Incidents"])
def get_incident_summary():
    return incident_registry.get_summary()


@app.get(
    "/incidents/{incident_id}",
    tags=["Incidents"]
)
def get_incident(incident_id: str):
    incident = incident_registry.get_incident(
        incident_id
    )

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found"
        )

    return incident


@app.get(
    "/incidents/{incident_id}/audit",
    tags=["Incidents"],
)
def get_incident_audit(incident_id: str):
    audit_events = incident_registry.get_audit_events(incident_id)

    if audit_events is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    return {
        "incident_id": incident_id,
        "total_events": len(audit_events),
        "events": audit_events,
    }


@app.post(
    "/incidents/{incident_id}/investigate",
    tags=["Investigation Agent"],
)
def investigate_incident(
    incident_id: str,
    request: InvestigationRequest | None = None,
    _principal: Principal = Depends(operator_required),
):
    incident = incident_registry.get_incident(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    try:
        result = investigation_agent.investigate(
            incident,
            request.mode if request else None,
        )
    except InvestigationConfigurationError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return result


@app.post(
    "/incidents/{incident_id}/recover",
    tags=["Recovery Agent"],
)
def recover_incident(
    incident_id: str,
    request: RecoveryRequest | None = None,
    _principal: Principal = Depends(operator_required),
):
    incident = incident_registry.get_incident(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    try:
        return recovery_agent.recover(
            incident,
            request.action if request else None,
        )
    except RecoveryPreconditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RecoveryActionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/incidents/{incident_id}/validate",
    tags=["Validation Agent"],
)
def validate_incident(
    incident_id: str,
    _principal: Principal = Depends(operator_required),
):
    incident = incident_registry.get_incident(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    try:
        return validation_agent.validate(incident)
    except ValidationPreconditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post(
    "/agents/orchestration/run",
    tags=["Multi-Agent Orchestration"],
)
def run_orchestration(
    request: OrchestrationRequest | None = None,
    _principal: Principal = Depends(operator_required),
):
    try:
        return multi_agent_orchestrator.run(
            request.incident_id if request else None,
            request.mode if request else None,
        )
    except OrchestrationIncidentError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post(
    "/incidents/{incident_id}/approval-request",
    tags=["Governance"],
)
def request_incident_approval(
    incident_id: str,
    request: ApprovalRequestBody | None = None,
    _principal: Principal = Depends(operator_required),
):
    incident = incident_registry.get_incident(incident_id)
    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    action = (
        request.action
        if request and request.action
        else recovery_agent.get_recommended_action(incident)
    )
    try:
        return governance_service.request_approval(incident, action)
    except GovernancePreconditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post(
    "/incidents/{incident_id}/approval",
    tags=["Governance"],
)
def decide_incident_approval(
    incident_id: str,
    request: ApprovalDecisionRequest,
    _principal: Principal = Depends(approver_required),
):
    incident = incident_registry.get_incident(incident_id)
    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found",
        )

    try:
        return governance_service.decide(incident, request)
    except GovernancePreconditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

