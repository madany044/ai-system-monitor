"""FastAPI main application."""
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.config import settings
from app.core.logger import logger
from app.db.base import init_db
from app.db.session import get_db
from app.models.incident import Incident, IncidentStatus, IncidentSeverity
from app.models.decision_log import DecisionLog
from app.agents.monitor_agent import MonitorAgent
from app.agents.reasoning_agent import ReasoningAgent
from app.agents.action_agent import ActionAgent
from app.scheduler.monitor_jobs import MonitorScheduler


# Global scheduler instance
scheduler = MonitorScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown."""
    # Startup
    logger.info("Initializing database...")
    init_db()
    
    logger.info("Starting scheduler...")
    scheduler.start()
    
    yield
    
    # Shutdown
    logger.info("Stopping scheduler...")
    scheduler.stop()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan
)


# Pydantic models for API
class IncidentResponse(BaseModel):
    """Incident response model."""
    id: int
    source: str
    source_url: str | None
    status: str
    severity: str
    error_message: str | None
    detected_at: datetime
    root_cause: str | None
    confidence_score: float | None
    action_taken: str | None
    
    class Config:
        from_attributes = True


class SimulateFailureRequest(BaseModel):
    """Request model for simulating failures."""
    source: str = "api"
    error_message: str = "Simulated failure for testing"
    severity: str = "medium"
    source_url: str | None = None

@app.get("/")
async def root():
    return {
        "message": "AI System Monitor is running",
        "docs": "/docs",
        "health": "/health"
    }

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "scheduler_running": scheduler.running
    }


@app.get("/incidents", response_model=List[IncidentResponse])
async def get_incidents(
    status: str | None = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """
    Get list of incidents.
    
    Args:
        status: Filter by status (optional)
        limit: Maximum number of incidents to return
        db: Database session
    """
    query = db.query(Incident)
    
    if status:
        query = query.filter(Incident.status == status)
    
    incidents = query.order_by(Incident.detected_at.desc()).limit(limit).all()
    
    return incidents


@app.get("/incidents/{incident_id}", response_model=IncidentResponse)
async def get_incident(
    incident_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific incident by ID."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    return incident


@app.post("/simulate-failure")
async def simulate_failure(
    request: SimulateFailureRequest,
    db: Session = Depends(get_db)
):
    """
    Simulate a failure for testing purposes.
    
    Creates a test incident that will be processed by the agents.
    """
    # Validate severity
    try:
        severity = IncidentSeverity(request.severity.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid severity: {request.severity}")
    
    incident = Incident(
        source=request.source,
        source_url=request.source_url,
        status=IncidentStatus.DETECTED.value,
        severity=severity.value,
        error_message=request.error_message,
        context_data={"simulated": True}
    )
    
    db.add(incident)
    db.commit()
    db.refresh(incident)
    
    logger.info(f"Simulated failure created: incident {incident.id}")
    
    return {
        "message": "Failure simulated",
        "incident_id": incident.id,
        "incident": IncidentResponse.model_validate(incident)
    }


@app.post("/incidents/{incident_id}/analyze")
async def analyze_incident(
    incident_id: int,
    db: Session = Depends(get_db)
):
    """Manually trigger reasoning agent for an incident."""
    try:
        reasoning_agent = ReasoningAgent(db)
        result = await reasoning_agent.execute(incident_id)
        await reasoning_agent.cleanup()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error analyzing incident: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/incidents/{incident_id}/action")
async def execute_action(
    incident_id: int,
    db: Session = Depends(get_db)
):
    """Manually trigger action agent for an incident."""
    try:
        action_agent = ActionAgent(db)
        result = await action_agent.execute(incident_id)
        await action_agent.cleanup()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error executing action: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/decision-logs")
async def get_decision_logs(
    incident_id: int | None = None,
    agent_type: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get decision logs."""
    query = db.query(DecisionLog)
    
    if incident_id:
        query = query.filter(DecisionLog.incident_id == incident_id)
    
    if agent_type:
        query = query.filter(DecisionLog.agent_type == agent_type)
    
    logs = query.order_by(DecisionLog.created_at.desc()).limit(limit).all()
    
    return logs


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )

