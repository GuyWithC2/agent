"""
Workflow Runner - Executes workflows by name with config.
Dispatches to appropriate workflow module.
"""
import json
import structlog
from typing import Dict, Any

logger = structlog.get_logger()


def run_workflow(name: str, config: Dict[str, Any]):
    """Main entry point for scheduler to run a workflow."""
    logger.info("workflow_dispatch", workflow=name)

    workflow_map = {
        "mobility_es": run_mobility_workflow,
        "mobility_eu": run_mobility_workflow,
        "marketplace_es": run_marketplace_workflow,
        "marketplace_eu": run_marketplace_workflow,
        "ett_es": run_ett_workflow,
        "dgt_learning": run_dgt_workflow,
        "spanish_learning": run_spanish_workflow,
        "application_tracking": run_application_tracking_workflow,
    }

    handler = workflow_map.get(name)
    if not handler:
        logger.warning("unknown_workflow", workflow=name)
        return

    try:
        handler(config)
    except Exception as e:
        logger.error("workflow_failed", workflow=name, error=str(e))
        raise


def run_mobility_workflow(config: Dict[str, Any]):
    """Run mobility job hunting workflow (ridehailing/delivery companies)."""
    from src.connectors import get_connector
    from src.models import get_db, log_event
    from src.intelligence import score_jobs, tailor_resume

    companies = config.get("companies", [])
    region = config.get("region", "ES")
    workflow_type = config.get("workflow_type", "mobility")

    logger.info("mobility_workflow_start", companies=companies, region=region)

    total_new = 0
    for company in companies:
        try:
            connector = get_connector(company)
            new_count = connector.run()
            total_new += new_count
            log_event(workflow_type, "fetch_complete", "company", None,
                     f"Fetched {new_count} new jobs from {company}",
                     {"company": company, "new_jobs": new_count})
        except Exception as e:
            logger.error("company_fetch_failed", company=company, error=str(e))
            log_event(workflow_type, "fetch_error", "company", None,
                     f"Failed to fetch {company}: {e}",
                     {"company": company, "error": str(e)}, "ERROR")

    # Score new jobs
    if total_new > 0:
        scored = score_jobs(region=region, workflow_type=workflow_type)
        log_event(workflow_type, "score_complete", "batch", None,
                 f"Scored {scored} jobs",
                 {"scored_count": scored})

    logger.info("mobility_workflow_complete", total_new=total_new)


def run_marketplace_workflow(config: Dict[str, Any]):
    """Run marketplace job hunting workflow (InfoJobs, LinkedIn, etc.)."""
    from src.connectors import get_connector
    from src.models import get_db, log_event
    from src.intelligence import score_jobs

    sources = config.get("sources", [])
    region = config.get("region", "ES")

    logger.info("marketplace_workflow_start", sources=sources, region=region)

    total_new = 0
    for source in sources:
        try:
            connector = get_connector(source)
            new_count = connector.run()
            total_new += new_count
            log_event("marketplace", "fetch_complete", "source", None,
                     f"Fetched {new_count} new jobs from {source}",
                     {"source": source, "new_jobs": new_count})
        except Exception as e:
            logger.error("source_fetch_failed", source=source, error=str(e))

    if total_new > 0:
        scored = score_jobs(region=region, workflow_type="marketplace")
        log_event("marketplace", "score_complete", "batch", None,
                 f"Scored {scored} jobs", {"scored_count": scored})


def run_ett_workflow(config: Dict[str, Any]):
    """Run ETT (temp agency) job hunting workflow."""
    from src.connectors import get_connector
    from src.models import get_db, log_event
    from src.intelligence import score_jobs

    agencies = config.get("agencies", [])
    priority_areas = config.get("priority_areas", [])

    logger.info("ett_workflow_start", agencies=agencies)

    total_new = 0
    for agency in agencies:
        try:
            connector = get_connector(agency)
            new_count = connector.run()
            total_new += new_count
            log_event("ett", "fetch_complete", "agency", None,
                     f"Fetched {new_count} new jobs from {agency}",
                     {"agency": agency, "new_jobs": new_count})
        except Exception as e:
            logger.error("agency_fetch_failed", agency=agency, error=str(e))

    if total_new > 0:
        scored = score_jobs(region="ES", workflow_type="ett")
        log_event("ett", "score_complete", "batch", None,
                 f"Scored {scored} jobs", {"scored_count": scored})


def run_dgt_workflow(config: Dict[str, Any]):
    """Run DGT learning workflow - fetch questions, update quiz bank."""
    from src.learning.dgt import fetch_dgt_questions, generate_daily_quiz
    from src.models import get_db, log_event

    licenses = config.get("licenses", ["motorcycle", "car"])
    topics = config.get("topics", [])

    logger.info("dgt_workflow_start", licenses=licenses)

    for license_type in licenses:
        try:
            # Fetch/update questions from DGT
            count = fetch_dgt_questions(license_type)
            log_event("dgt_learning", "questions_updated", "license", None,
                     f"Updated {count} questions for {license_type}",
                     {"license": license_type, "count": count})

            # Generate daily quiz
            quiz = generate_daily_quiz(license_type, topics)
            log_event("dgt_learning", "quiz_generated", "license", None,
                     f"Generated daily quiz for {license_type}",
                     {"license": license_type, "questions": len(quiz)})
        except Exception as e:
            logger.error("dgt_workflow_failed", license=license_type, error=str(e))


def run_spanish_workflow(config: Dict[str, Any]):
    """Run Spanish learning workflow - daily practice reminder, vocab review."""
    from src.learning.spanish import generate_daily_practice, update_streak
    from src.models import get_db, log_event

    level = config.get("current_level", "A1")
    focus = config.get("focus", "speaking_fluency")
    duration = config.get("practice_duration_minutes", 30)

    logger.info("spanish_workflow_start", level=level, focus=focus)

    try:
        # Update streak
        streak = update_streak()
        log_event("spanish_learning", "streak_updated", "progress", None,
                 f"Streak updated to {streak} days", {"streak_days": streak})

        # Generate daily practice plan
        practice = generate_daily_practice(level, focus, duration)
        log_event("spanish_learning", "practice_generated", "session", None,
                 f"Generated {focus} practice for {level}",
                 {"level": level, "focus": focus, "duration": duration, "exercises": len(practice)})
    except Exception as e:
        logger.error("spanish_workflow_failed", error=str(e))


def run_application_tracking_workflow(config: Dict[str, Any]):
    """Run application tracking - check statuses, send reminders."""
    from src.models import get_db, log_event
    from datetime import date

    logger.info("application_tracking_start")

    conn = get_db()

    # Check for follow-ups due today
    due_today = conn.execute("""
        SELECT a.id, j.title, c.name AS company, a.follow_up_date
        FROM applications a
        JOIN jobs j ON a.job_id = j.id
        JOIN companies c ON j.company_id = c.id
        WHERE a.follow_up_date = ?
          AND a.status NOT IN ('OFFER', 'REJECTED', 'WITHDRAWN')
    """, (date.today().isoformat(),)).fetchall()

    for row in due_today:
        log_event("application_tracking", "followup_due", "application", row["id"],
                 f"Follow-up due for {row['title']} at {row['company']}",
                 {"application_id": row["id"], "title": row["title"], "company": row["company"]})

    # Auto-update stale applications
    stale = conn.execute("""
        UPDATE applications
        SET status = 'NO_RESPONSE'
        WHERE status = 'APPLIED'
          AND applied_at < datetime('now', '-30 days')
          AND (follow_up_date IS NULL OR follow_up_date < date('now'))
    """)
    conn.commit()

    if stale.rowcount > 0:
        log_event("application_tracking", "auto_update", "batch", None,
                 f"Marked {stale.rowcount} applications as NO_RESPONSE",
                 {"count": stale.rowcount})

    conn.close()
    logger.info("application_tracking_complete", followups_due=len(due_today))