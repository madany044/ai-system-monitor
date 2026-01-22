"""Monitor agent for detecting system failures and anomalies."""
import time
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from app.agents.base_agent import BaseAgent
from app.core.logger import logger
from app.models.incident import Incident, IncidentStatus, IncidentSeverity
from app.services.api_watcher import APIWatcher
from app.services.github_service import GitHubService


class MonitorAgent(BaseAgent):
    """Agent responsible for monitoring external systems and detecting incidents."""
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.api_watcher = APIWatcher()
        self.github_service = GitHubService()
    
    async def execute(
        self,
        targets: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Execute monitoring checks on configured targets.
        
        Args:
            targets: Optional list of monitoring targets. If None, uses default targets.
                    Format: [
                        {
                            "type": "api",
                            "url": "https://api.example.com/health",
                            "expected_status": 200,
                            "expected_keys": ["status"]
                        },
                        {
                            "type": "github",
                            "owner": "owner",
                            "repo": "repo"
                        }
                    ]
        
        Returns:
            Dictionary with monitoring results
        """
        if targets is None:
            targets = self._get_default_targets()
        
        incidents_created = []
        start_time = time.time()
        
        for target in targets:
            try:
                target_type = target.get("type", "api")
                
                if target_type == "api":
                    incident = await self._check_api(target)
                elif target_type == "github":
                    incident = await self._check_github(target)
                else:
                    logger.warning(f"Unknown target type: {target_type}")
                    continue
                
                if incident:
                    incidents_created.append(incident.id)
                    
            except Exception as e:
                logger.error(f"Error monitoring target {target}: {e}")
                self.log_decision(
                    decision="monitor_failed",
                    input_data=target,
                    success=False,
                    error_message=str(e)
                )
        
        execution_time = int((time.time() - start_time) * 1000)
        
        self.log_decision(
            decision="monitor_complete",
            input_data={"targets_count": len(targets)},
            output_data={"incidents_created": incidents_created},
            execution_time_ms=execution_time
        )
        
        return {
            "targets_checked": len(targets),
            "incidents_created": len(incidents_created),
            "incident_ids": incidents_created,
            "execution_time_ms": execution_time
        }
    
    async def _check_api(self, target: Dict[str, Any]) -> Optional[Incident]:
        """Check an API endpoint and create incident if unhealthy."""
        url = target.get("url")
        if not url:
            return None
        
        result = self.api_watcher.check_endpoint(
            url=url,
            method=target.get("method", "GET"),
            headers=target.get("headers"),
            expected_status=target.get("expected_status", 200),
            expected_keys=target.get("expected_keys")
        )
        
        if not result["healthy"]:
            severity = self._determine_severity(result)
            
            incident = Incident(
                source="api",
                source_url=url,
                status=IncidentStatus.DETECTED.value,
                severity=severity.value,
                error_message=result.get("error"),
                response_code=result.get("status_code"),
                response_time_ms=result.get("response_time_ms"),
                context_data={
                    "expected_status": target.get("expected_status", 200),
                    "expected_keys": target.get("expected_keys"),
                    "structure_valid": result.get("structure_valid", False)
                }
            )
            
            self.db.add(incident)
            self.db.commit()
            self.db.refresh(incident)
            
            logger.warning(f"Incident created: API {url} is unhealthy - {result.get('error')}")
            
            self.log_decision(
                decision="create_incident",
                reasoning=f"API check failed: {result.get('error')}",
                input_data=target,
                output_data={"incident_id": incident.id},
                incident_id=incident.id
            )
            
            return incident
        
        return None
    
    async def _check_github(self, target: Dict[str, Any]) -> Optional[Incident]:
        """Check a GitHub repository and create incident if issues detected."""
        owner = target.get("owner")
        repo = target.get("repo")
        
        if not owner or not repo:
            return None
        
        result = self.github_service.check_repository(owner, repo)
        
        if not result["healthy"]:
            severity = IncidentSeverity.MEDIUM
            
            incident = Incident(
                source="github",
                source_url=f"https://github.com/{owner}/{repo}",
                status=IncidentStatus.DETECTED.value,
                severity=severity.value,
                error_message=result.get("error"),
                context_data={"owner": owner, "repo": repo}
            )
            
            self.db.add(incident)
            self.db.commit()
            self.db.refresh(incident)
            
            logger.warning(f"Incident created: GitHub {owner}/{repo} check failed - {result.get('error')}")
            
            self.log_decision(
                decision="create_incident",
                reasoning=f"GitHub check failed: {result.get('error')}",
                input_data=target,
                output_data={"incident_id": incident.id},
                incident_id=incident.id
            )
            
            return incident
        
        return None
    
    def _determine_severity(self, result: Dict[str, Any]) -> IncidentSeverity:
        """Determine incident severity based on check results."""
        status_code = result.get("status_code")
        error = result.get("error", "")
        
        if status_code and status_code >= 500:
            return IncidentSeverity.CRITICAL
        elif status_code and status_code >= 400:
            return IncidentSeverity.HIGH
        elif "timeout" in error.lower():
            return IncidentSeverity.HIGH
        else:
            return IncidentSeverity.MEDIUM
    
    def _get_default_targets(self) -> List[Dict[str, Any]]:
        """Get default monitoring targets (can be overridden)."""
        return [
            {
                "type": "api",
                "url": "https://httpbin.org/status/200",
                "expected_status": 200
            }
        ]
    
    def cleanup(self):
        """Cleanup resources."""
        self.api_watcher.close()
        self.github_service.close()

