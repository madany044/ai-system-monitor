"""Reasoning agent for analyzing incidents using LLM."""
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from sqlalchemy.orm import Session

from app.agents.base_agent import BaseAgent
from app.core.logger import logger
from app.models.incident import Incident, IncidentStatus
from app.services.ollama_client import OllamaClient


class ReasoningAgent(BaseAgent):
    """Agent responsible for reasoning about incidents using LLM."""
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.ollama_client = OllamaClient()
        self.prompt_template = self._load_prompt_template()
    
    async def execute(self, incident_id: int) -> Dict[str, Any]:
        """
        Analyze an incident and generate reasoning using LLM.
        
        Args:
            incident_id: ID of the incident to analyze
            
        Returns:
            Dictionary with reasoning results
        """
        start_time = time.time()
        
        # Fetch incident
        incident = self.db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise ValueError(f"Incident {incident_id} not found")
        
        if incident.status != IncidentStatus.DETECTED.value:
            logger.warning(f"Incident {incident_id} already analyzed")
            return {"status": "already_analyzed", "incident_id": incident_id}
        
        # Update status
        incident.status = IncidentStatus.ANALYZING.value
        self.db.commit()
        
        try:
            # Prepare prompt
            prompt = self._build_prompt(incident)
            
            # Call Ollama
            reasoning_output = await self.ollama_client.generate_json(
                prompt=prompt,
                system_prompt="You are an expert system analyst. Analyze incidents and provide structured reasoning.",
                temperature=0.3
            )
            
            # Extract results
            root_cause = reasoning_output.get("root_cause", "")
            explanation = reasoning_output.get("explanation", "")
            confidence = reasoning_output.get("confidence_score", 0.0)
            
            # Update incident
            incident.reasoning_output = explanation
            incident.root_cause = root_cause
            incident.confidence_score = float(confidence)
            incident.analyzed_at = datetime.now()
            incident.status = IncidentStatus.DETECTED.value  # Back to detected, waiting for action
            self.db.commit()
            
            execution_time = int((time.time() - start_time) * 1000)
            
            self.log_decision(
                decision="analyze_incident",
                reasoning=f"Analyzed incident with confidence {confidence}",
                input_data={"incident_id": incident_id},
                output_data=reasoning_output,
                incident_id=incident_id,
                execution_time_ms=execution_time
            )
            
            logger.info(f"Incident {incident_id} analyzed: {root_cause} (confidence: {confidence})")
            
            return {
                "incident_id": incident_id,
                "root_cause": root_cause,
                "explanation": explanation,
                "confidence_score": confidence,
                "execution_time_ms": execution_time
            }
            
        except Exception as e:
            logger.error(f"Error analyzing incident {incident_id}: {e}")
            incident.status = IncidentStatus.DETECTED.value
            self.db.commit()
            
            self.log_decision(
                decision="analyze_failed",
                input_data={"incident_id": incident_id},
                success=False,
                error_message=str(e),
                incident_id=incident_id
            )
            
            raise
    
    def _build_prompt(self, incident: Incident) -> str:
        """Build the reasoning prompt from incident data."""
        prompt = self.prompt_template.format(
            source=incident.source,
            source_url=incident.source_url or "N/A",
            error_message=incident.error_message or "N/A",
            response_code=incident.response_code or "N/A",
            response_time_ms=incident.response_time_ms or "N/A",
            severity=incident.severity,
            context_data=str(incident.context_data) if incident.context_data else "N/A"
        )
        return prompt
    
    def _load_prompt_template(self) -> str:
        """Load the reasoning prompt template from file."""
        prompt_path = Path("prompts/reasoning_prompt.txt")
        
        if prompt_path.exists():
            return prompt_path.read_text()
        else:
            # Fallback template
            return """Analyze the following system incident:

Source: {source}
URL: {source_url}
Error: {error_message}
HTTP Status: {response_code}
Response Time: {response_time_ms}ms
Severity: {severity}
Context: {context_data}

Provide a JSON response with:
- "root_cause": Brief explanation of what likely caused the issue
- "explanation": Detailed analysis of what changed and why it failed
- "confidence_score": A number between 0.0 and 1.0 indicating confidence in the analysis

JSON Response:"""
    
    async def cleanup(self):
        """Cleanup resources."""
        await self.ollama_client.close()

