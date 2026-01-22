"""Action agent for deciding and executing corrective actions."""
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from sqlalchemy.orm import Session

from app.agents.base_agent import BaseAgent
from app.core.logger import logger
from app.models.incident import Incident, IncidentStatus
from app.services.ollama_client import OllamaClient


class ActionAgent(BaseAgent):
    """Agent responsible for deciding and executing corrective actions."""
    
    # Action types
    ACTION_NOTIFY = "notify"
    ACTION_RETRY = "retry"
    ACTION_FIX = "fix"
    ACTION_IGNORE = "ignore"
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.ollama_client = OllamaClient()
        self.prompt_template = self._load_prompt_template()
    
    async def execute(self, incident_id: int) -> Dict[str, Any]:
        """
        Decide on and execute corrective action for an incident.
        
        Args:
            incident_id: ID of the incident to act upon
            
        Returns:
            Dictionary with action results
        """
        start_time = time.time()
        
        # Fetch incident
        incident = self.db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise ValueError(f"Incident {incident_id} not found")
        
        if not incident.reasoning_output:
            logger.warning(f"Incident {incident_id} not yet analyzed by Reasoning Agent")
            return {"status": "not_analyzed", "incident_id": incident_id}
        
        try:
            # Prepare prompt
            prompt = self._build_prompt(incident)
            
            # Call Ollama for decision
            decision_output = await self.ollama_client.generate_json(
                prompt=prompt,
                system_prompt="You are an expert system operator. Decide on safe corrective actions.",
                temperature=0.2  # Lower temperature for more deterministic decisions
            )
            
            # Extract decision
            action = decision_output.get("action", self.ACTION_NOTIFY)
            action_reasoning = decision_output.get("reasoning", "")
            action_details = decision_output.get("action_details", {})
            
            # Validate action
            valid_actions = [self.ACTION_NOTIFY, self.ACTION_RETRY, self.ACTION_FIX, self.ACTION_IGNORE]
            if action not in valid_actions:
                logger.warning(f"Invalid action '{action}', defaulting to 'notify'")
                action = self.ACTION_NOTIFY
            
            # Execute action (placeholder implementations)
            execution_result = await self._execute_action(action, incident, action_details)
            
            # Update incident
            incident.action_taken = action
            incident.action_details = {
                "reasoning": action_reasoning,
                "details": action_details,
                "execution_result": execution_result
            }
            
            if action == self.ACTION_IGNORE:
                incident.status = IncidentStatus.IGNORED.value
            elif execution_result.get("success", False):
                incident.status = IncidentStatus.RESOLVED.value
                incident.resolved_at = datetime.now()
            
            self.db.commit()
            
            execution_time = int((time.time() - start_time) * 1000)
            
            self.log_decision(
                decision=f"execute_{action}",
                reasoning=action_reasoning,
                input_data={"incident_id": incident_id, "reasoning_output": incident.reasoning_output},
                output_data=decision_output,
                incident_id=incident_id,
                execution_time_ms=execution_time
            )
            
            logger.info(f"Action '{action}' executed for incident {incident_id}")
            
            return {
                "incident_id": incident_id,
                "action": action,
                "reasoning": action_reasoning,
                "execution_result": execution_result,
                "execution_time_ms": execution_time
            }
            
        except Exception as e:
            logger.error(f"Error executing action for incident {incident_id}: {e}")
            
            self.log_decision(
                decision="action_failed",
                input_data={"incident_id": incident_id},
                success=False,
                error_message=str(e),
                incident_id=incident_id
            )
            
            raise
    
    async def _execute_action(
        self,
        action: str,
        incident: Incident,
        action_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the decided action.
        
        Args:
            action: Action to execute
            incident: Incident instance
            action_details: Additional action parameters
            
        Returns:
            Execution result dictionary
        """
        if action == self.ACTION_NOTIFY:
            # Placeholder: In production, send notification (email, Slack, etc.)
            logger.info(f"[NOTIFY] Incident {incident.id}: {incident.error_message}")
            return {"success": True, "message": "Notification logged"}
        
        elif action == self.ACTION_RETRY:
            # Placeholder: Retry the failed operation
            logger.info(f"[RETRY] Retrying operation for incident {incident.id}")
            # In production, implement actual retry logic
            return {"success": True, "message": "Retry attempted", "retry_count": 1}
        
        elif action == self.ACTION_FIX:
            # Placeholder: Apply automated fix
            logger.warning(f"[FIX] Automated fix requested for incident {incident.id} - NOT IMPLEMENTED")
            # In production, implement safe automated fixes
            return {"success": False, "message": "Automated fixes not implemented", "safe": True}
        
        elif action == self.ACTION_IGNORE:
            # Ignore the incident
            logger.info(f"[IGNORE] Ignoring incident {incident.id}")
            return {"success": True, "message": "Incident ignored"}
        
        else:
            return {"success": False, "message": f"Unknown action: {action}"}
    
    def _build_prompt(self, incident: Incident) -> str:
        """Build the action decision prompt from incident data."""
        prompt = self.prompt_template.format(
            source=incident.source,
            source_url=incident.source_url or "N/A",
            error_message=incident.error_message or "N/A",
            root_cause=incident.root_cause or "N/A",
            reasoning_output=incident.reasoning_output or "N/A",
            confidence_score=incident.confidence_score or 0.0,
            severity=incident.severity
        )
        return prompt
    
    def _load_prompt_template(self) -> str:
        """Load the action prompt template from file."""
        prompt_path = Path("prompts/action_prompt.txt")
        
        if prompt_path.exists():
            return prompt_path.read_text()
        else:
            # Fallback template
            return """Based on the following incident analysis, decide on a corrective action:

Source: {source}
URL: {source_url}
Error: {error_message}
Root Cause: {root_cause}
Analysis: {reasoning_output}
Confidence: {confidence_score}
Severity: {severity}

Available actions:
- "notify": Log notification (safe, always available)
- "retry": Retry the failed operation (safe)
- "fix": Apply automated fix (only if safe and deterministic)
- "ignore": Ignore if false positive or low priority

Provide a JSON response with:
- "action": One of the action types above
- "reasoning": Why this action was chosen
- "action_details": Any additional parameters for the action

IMPORTANT: Only choose "fix" if the fix is 100% safe and deterministic. Default to "notify" if uncertain.

JSON Response:"""
    
    async def cleanup(self):
        """Cleanup resources."""
        await self.ollama_client.close()

