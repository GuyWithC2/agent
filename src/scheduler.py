"""
APScheduler Setup - Background job scheduler with SQLite persistence.
Runs all workflows on their defined cron schedules.
"""
import random
import yaml
from pathlib import Path
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.executors.pool import ThreadPoolExecutor
import structlog

from src.models import get_db, DB_PATH

logger = structlog.get_logger()

SCHEDULES_PATH = Path("schedules.yaml")
CONFIG_PATH = Path("config.yaml")


class JobScheduler:
    """Manages all scheduled workflows."""

    def __init__(self):
        self.scheduler = None
        self.workflows = {}
        self._load_config()

    def _load_config(self):
        """Load schedules and config from YAML files."""
        with open(SCHEDULES_PATH) as f:
            self.schedules = yaml.safe_load(f)["workflows"]
        with open(CONFIG_PATH) as f:
            self.config = yaml.safe_load(f)

    def start(self):
        """Start the background scheduler."""
        # Use memory jobstore to avoid SQLite lock contention with app DB
        from apscheduler.jobstores.memory import MemoryJobStore
        jobstores = {
            'default': MemoryJobStore()
        }
        executors = {
            'default': ThreadPoolExecutor(max_workers=4)
        }
        job_defaults = {
            'coalesce': True,
            'max_instances': 1,
            'misfire_grace_time': 300
        }

        self.scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone=self.config["scheduler"]["timezone"]
        )

        # Register all enabled workflows
        for wf in self.schedules:
            if wf.get("enabled", True):
                self._register_workflow(wf)

        self.scheduler.start()
        logger.info("scheduler_started", jobs=len(self.scheduler.get_jobs()))

    def _register_workflow(self, wf: dict):
        """Register a single workflow with the scheduler."""
        name = wf["name"]
        cron = wf["cron"]
        jitter = self.config["scheduler"].get("jitter_minutes", 5)

        # Parse cron expression
        parts = cron.split()
        if len(parts) != 5:
            logger.warning("invalid_cron", workflow=name, cron=cron)
            return

        minute, hour, day, month, dow = parts

        # Add jitter to minute if it's a simple */N pattern
        if minute.startswith("*/"):
            base = int(minute[2:])
            minute = str(random.randint(0, base - 1)) + f"/{base}"

        trigger = {
            'minute': minute,
            'hour': hour,
            'day': day,
            'month': month,
            'day_of_week': dow
        }

        job = self.scheduler.add_job(
            self._run_workflow,
            trigger='cron',
            args=[name, wf.get("config", {})],
            id=name,
            name=wf.get("display_name", name),
            replace_existing=True,
            **trigger
        )
        self.workflows[name] = job
        next_run = getattr(job, 'next_run_time', None)
        logger.info("workflow_registered", workflow=name, cron=cron, next_run=next_run)

    def _run_workflow(self, name: str, config: dict):
        """Execute a workflow by name."""
        logger.info("workflow_start", workflow=name)
        self._log_event(name, "workflow_start", "workflow", None, f"Starting {name}")

        try:
            # Import here to avoid circular imports
            from src.workflows import run_workflow
            run_workflow(name, config)
            self._log_event(name, "workflow_complete", "workflow", None, f"Completed {name}")
            logger.info("workflow_complete", workflow=name)
        except Exception as e:
            self._log_event(name, "workflow_error", "workflow", None, f"Error in {name}: {e}", level="ERROR")
            logger.error("workflow_error", workflow=name, error=str(e))

    def _log_event(self, workflow: str, event_type: str, entity_type: str, entity_id: int, message: str, details: dict = None, level: str = "INFO"):
        """Log event to database."""
        conn = get_db()
        conn.execute("""
            INSERT INTO events (workflow, event_type, entity_type, entity_id, message, details, level)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (workflow, event_type, entity_type, entity_id, message, json.dumps(details) if details else None, level))
        conn.commit()
        conn.close()

    def stop(self):
        """Stop the scheduler gracefully."""
        if self.scheduler:
            self.scheduler.shutdown(wait=True)
            logger.info("scheduler_stopped")

    def get_job_status(self) -> list:
        """Get status of all scheduled jobs."""
        if not self.scheduler:
            return []
        jobs = []
        try:
            for job in self.scheduler.get_jobs():
                jobs.append({
                    "id": job.id,
                    "name": job.name,
                    "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger)
                })
        except Exception:
            pass
        return jobs

    def trigger_now(self, workflow_name: str):
        """Manually trigger a workflow immediately."""
        if workflow_name in self.workflows:
            self.scheduler.add_job(
                self._run_workflow,
                args=[workflow_name, next(wf["config"] for wf in self.schedules if wf["name"] == workflow_name)],
                id=f"{workflow_name}_manual_{datetime.now().timestamp()}",
                name=f"{workflow_name} (manual)"
            )
            logger.info("manual_trigger", workflow=workflow_name)
        else:
            logger.warning("workflow_not_found", workflow=workflow_name)


import json  # For _log_event


# Global scheduler instance
scheduler = JobScheduler()