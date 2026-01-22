"""Base agent class for all monitoring agents."""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import logger
from app.models.decision_log import DecisionLog


class BaseAgent(ABC):
    """Base class for all agents in the system."""
    
    def __init__(self, db: Session):
        """
        Initialize the agent.
        
        Args:
            db: Database session
        """
        self.db = db
        self.agent_type = self.__class__.__name__.lower().replace("agent", "")
    
    @abstractmethod
    async def execute(self, *args, **kwargs) -> Dict[str, Any]:
        """
        Execute the agent's main logic.
        
        Must be implemented by subclasses.
        """
        pass
    
    def log_decision(
        self,
        decision: str,
        reasoning: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
        incident_id: Optional[int] = None,
        execution_time_ms: Optional[int] = None,
        success: bool = True,
        error_message: Optional[str] = None
    ) -> DecisionLog:
        """
        Log a decision made by the agent.
        
        Args:
            decision: The decision made
            reasoning: Optional reasoning for the decision
            input_data: Input data to the agent
            output_data: Output data from the agent
            incident_id: Associated incident ID if any
            execution_time_ms: Execution time in milliseconds
            success: Whether the operation was successful
            error_message: Error message if failed
            
        Returns:
            Created DecisionLog instance
        """
        decision_log = DecisionLog(
            agent_type=self.agent_type,
            decision=decision,
            reasoning=reasoning,
            input_data=input_data,
            output_data=output_data,
            incident_id=incident_id,
            execution_time_ms=execution_time_ms,
            success="true" if success else "false",
            error_message=error_message
        )
        
        self.db.add(decision_log)
        self.db.commit()
        self.db.refresh(decision_log)
        
        logger.info(f"[{self.agent_type.upper()}] Decision logged: {decision}")
        
        return decision_log

