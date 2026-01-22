"""Scheduled monitoring jobs."""
from typing import List

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import logger
from app.agents.monitor_agent import MonitorAgent
from app.agents.reasoning_agent import ReasoningAgent
from app.agents.action_agent import ActionAgent
from app.models.incident import Incident, IncidentStatus
from app.db.base import SessionLocal


class MonitorScheduler:
    """Scheduler for running monitoring and agent tasks."""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.running = False
    
    def start(self):
        """Start the scheduler."""
        if self.running:
            logger.warning("Scheduler already running")
            return
        
        # Schedule monitoring job
        self.scheduler.add_job(
            self._monitor_job,
            "interval",
            seconds=settings.monitor_interval_seconds,
            id="monitor_job",
            replace_existing=True
        )
        
        # Schedule agent processing job (runs more frequently to process incidents)
        self.scheduler.add_job(
            self._process_incidents_job,
            "interval",
            seconds=60,  # Check for new incidents every minute
            id="process_incidents_job",
            replace_existing=True
        )
        
        self.scheduler.start()
        self.running = True
        logger.info(f"Scheduler started (monitor interval: {settings.monitor_interval_seconds}s)")
    
    def stop(self):
        """Stop the scheduler."""
        if self.running:
            self.scheduler.shutdown()
            self.running = False
            logger.info("Scheduler stopped")
    
    async def _monitor_job(self):
        """Periodic monitoring job."""
        db = SessionLocal()
        try:
            logger.info("Running scheduled monitoring job")
            monitor_agent = MonitorAgent(db)
            result = await monitor_agent.execute()
            logger.info(f"Monitoring complete: {result}")
            monitor_agent.cleanup()
        except Exception as e:
            logger.error(f"Error in monitoring job: {e}")
        finally:
            db.close()
    
    async def _process_incidents_job(self):
        """Process detected incidents through reasoning and action agents."""
        db = SessionLocal()
        try:
            # Find incidents that need processing
            detected_incidents = db.query(Incident).filter(
                Incident.status == IncidentStatus.DETECTED.value
            ).limit(5).all()  # Process up to 5 at a time
            
            if not detected_incidents:
                return
            
            logger.info(f"Processing {len(detected_incidents)} incidents")
            
            reasoning_agent = ReasoningAgent(db)
            action_agent = ActionAgent(db)
            
            for incident in detected_incidents:
                try:
                    # Step 1: Reasoning
                    reasoning_result = await reasoning_agent.execute(incident.id)
                    logger.info(f"Reasoning complete for incident {incident.id}")
                    
                    # Step 2: Action (only if reasoning succeeded)
                    if reasoning_result.get("confidence_score", 0) > 0:
                        action_result = await action_agent.execute(incident.id)
                        logger.info(f"Action complete for incident {incident.id}: {action_result.get('action')}")
                    
                except Exception as e:
                    logger.error(f"Error processing incident {incident.id}: {e}")
            
            await reasoning_agent.cleanup()
            await action_agent.cleanup()
            
        except Exception as e:
            logger.error(f"Error in incident processing job: {e}")
        finally:
            db.close()

