"""Incident model for tracking system failures and anomalies."""
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON
from sqlalchemy.sql import func

from app.db.base import Base


class IncidentStatus(str, Enum):
    """Incident status enumeration."""
    DETECTED = "detected"
    ANALYZING = "analyzing"
    RESOLVED = "resolved"
    IGNORED = "ignored"


class IncidentSeverity(str, Enum):
    """Incident severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Incident(Base):
    """Incident model representing a detected system anomaly."""
    
    __tablename__ = "incidents"
    
    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(100), nullable=False, index=True)  # e.g., "api", "github", "file"
    source_url = Column(String(500), nullable=True)
    status = Column(String(20), default=IncidentStatus.DETECTED.value, index=True)
    severity = Column(String(20), default=IncidentSeverity.MEDIUM.value)
    
    # Detection details
    detected_at = Column(DateTime, default=func.now(), nullable=False, index=True)
    error_message = Column(Text, nullable=True)
    response_code = Column(Integer, nullable=True)
    response_time_ms = Column(Float, nullable=True)
    
    # Context data
    context_data = Column(JSON, nullable=True)  # Store additional context as JSON
    
    # Analysis results (populated by Reasoning Agent)
    reasoning_output = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=True)
    root_cause = Column(Text, nullable=True)
    
    # Action taken (populated by Action Agent)
    action_taken = Column(String(100), nullable=True)
    action_details = Column(JSON, nullable=True)
    
    # Timestamps
    analyzed_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    def __repr__(self) -> str:
        return f"<Incident(id={self.id}, source={self.source}, status={self.status}, severity={self.severity})>"

