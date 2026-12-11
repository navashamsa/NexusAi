
from datetime import datetime, timezone

from fastapi import FastAPI

from backend.config.settings import settings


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
