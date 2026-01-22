"""Decision log model for tracking agent decisions and actions."""
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class DecisionLog(Base):
    """Decision log model for tracking all agent decisions."""
    
    __tablename__ = "decision_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"), nullable=True, index=True)
    agent_type = Column(String(50), nullable=False, index=True)  # "monitor", "reasoning", "action"
    
    # Decision details
    decision = Column(String(100), nullable=False)  # e.g., "create_incident", "retry", "notify"
    reasoning = Column(Text, nullable=True)
    input_data = Column(JSON, nullable=True)  # Input to the agent
    output_data = Column(JSON, nullable=True)  # Output from the agent
    
    # Metadata
    execution_time_ms = Column(Integer, nullable=True)
    success = Column(String(10), default="true")  # "true" or "false"
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False, index=True)
    
    # Relationship
    incident = relationship("Incident", backref="decision_logs")
    
    def __repr__(self) -> str:
        return f"<DecisionLog(id={self.id}, agent={self.agent_type}, decision={self.decision})>"

