
from datetime import datetime, timezone

from fastapi import FastAPI

from backend.config.settings import settings

from fastapi import HTTPException

from backend.simulator.enterprise import enterprise_simulator


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version
)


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


@app.get("/agents", tags=["Agents"])
def get_agents():
    return {
        "total_agents": 4,
        "agents": [
            {
                "id": "AGENT-001",
                "name": "Monitoring Agent",
                "responsibility": "Detect operational failures",
                "status": "planned"
            },
            {
                "id": "AGENT-002",
                "name": "Investigation Agent",
                "responsibility": "Identify root causes",
                "status": "planned"
            },
            {
                "id": "AGENT-003",
                "name": "Recovery Agent",
                "responsibility": "Execute corrective actions",
                "status": "planned"
            },
            {
                "id": "AGENT-004",
                "name": "Validation Agent",
                "responsibility": "Validate system recovery",
                "status": "planned"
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
