"""
Main Entry Point - Starts scheduler and dashboard.
Run with: python main.py
Or double-click start.bat
"""
import sys
import signal
import structlog
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.models import init_db
from src.scheduler import scheduler
from src.dashboard import run_dashboard

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(20),  # INFO level
)

logger = structlog.get_logger()


def run_cli():
    """Run in CLI mode - show data and exit."""
    from src.models import get_db
    from src.config import load_config
    from src.intelligence import JobScorer
    
    config = load_config()
    conn = get_db()
    
    print("=" * 60)
    print("JOB & LEARNING AGENT - CLI MODE")
    print("=" * 60)
    
    # Companies
    companies = conn.execute("SELECT name, category, region FROM companies WHERE is_active=1").fetchall()
    print(f"\nCOMPANIES ({len(companies)}):")
    for c in companies:
        print(f"  - {c['name']} ({c['category']}, {c['region']})")
    
    # Recent jobs
    jobs = conn.execute("""
        SELECT j.title, c.name as company, j.location, j.fetched_at
        FROM jobs j
        JOIN companies c ON j.company_id = c.id
        ORDER BY j.fetched_at DESC
        LIMIT 10
    """).fetchall()
    print(f"\nRECENT JOBS ({len(jobs)}):")
    for j in jobs:
        print(f"  - {j['title']} @ {j['company']} ({j['location'] or 'Remote'}) [{j['fetched_at'][:16]}]")
    
    # Job scores
    scores = conn.execute("""
        SELECT j.title, c.name as company, js.verdict, js.score, js.reasoning
        FROM job_scores js
        JOIN jobs j ON js.job_id = j.id
        JOIN companies c ON j.company_id = c.id
        ORDER BY js.score DESC
        LIMIT 10
    """).fetchall()
    print(f"\nSCORED JOBS ({len(scores)}):")
    for s in scores:
        verdict_emoji = "[GO]" if s['verdict'] == 'GO' else "[NO]" if s['verdict'] == 'NO_GO' else "[--]"
        print(f"  {verdict_emoji} {s['score']} - {s['title']} @ {s['company']} ({s['verdict']})")
        if s['reasoning']:
            print(f"      Reason: {s['reasoning'][:80]}...")
    
    # Applications
    apps = conn.execute("""
        SELECT j.title, c.name as company, a.status, a.applied_at, a.follow_up_date
        FROM applications a
        JOIN jobs j ON a.job_id = j.id
        JOIN companies c ON j.company_id = c.id
        ORDER BY a.applied_at DESC NULLS LAST
        LIMIT 10
    """).fetchall()
    print(f"\nAPPLICATIONS ({len(apps)}):")
    for a in apps:
        status_map = {"NEW":"[NEW]","APPLIED":"[SENT]","INTERVIEW":"[INT]","OFFER":"[OFFER]","REJECTED":"[NO]","WITHDRAWN":"[WD]"}
        status_emoji = status_map.get(a['status'], "[?]")
        followup = f" (followup: {a['follow_up_date']})" if a['follow_up_date'] else ""
        print(f"  {status_emoji} {a['status']} - {a['title']} @ {a['company']}{followup}")
    
    # DGT progress
    dgt = conn.execute("""
        SELECT license_type, COUNT(*) as sessions, AVG(score) as avg_score
        FROM dgt_sessions
        GROUP BY license_type
    """).fetchall()
    print(f"\nDGT PROGRESS:")
    for d in dgt:
        print(f"  {d['license_type'].title()}: {d['sessions']} sessions, avg {d['avg_score']:.1f}%")
    
    # Spanish progress
    sp = conn.execute("""
        SELECT date, speaking_minutes, vocab_reviewed, new_words_learned, streak_days
        FROM spanish_progress
        ORDER BY date DESC
        LIMIT 7
    """).fetchall()
    print(f"\nSPANISH PROGRESS (last 7 days):")
    for s in sp:
        print(f"  {s['date']}: {s['speaking_minutes']}min speak, {s['vocab_reviewed']} vocab, {s['new_words_learned']} new, streak {s['streak_days']}")
    
    # Upcoming followups
    followups = conn.execute("""
        SELECT j.title, c.name as company, a.follow_up_date, a.status
        FROM applications a
        JOIN jobs j ON a.job_id = j.id
        JOIN companies c ON j.company_id = c.id
        WHERE a.follow_up_date IS NOT NULL
          AND a.follow_up_date >= date('now')
          AND a.status NOT IN ('OFFER', 'REJECTED', 'WITHDRAWN')
        ORDER BY a.follow_up_date
        LIMIT 5
    """).fetchall()
    print(f"\nUPCOMING FOLLOW-UPS:")
    for f in followups:
        print(f"  {f['follow_up_date']} - {f['title']} @ {f['company']} ({f['status']})")
    
    print("\n" + "=" * 60)
    print("Run 'python main.py' for interactive TUI dashboard")
    print("=" * 60)


def main():
    """Main application entry point."""
    # Check for CLI mode
    if "--cli" in sys.argv or len(sys.argv) > 1 and sys.argv[1] == "cli":
        init_db()
        from src.models import seed_companies, seed_dgt_questions, seed_spanish_vocab
        seed_companies()
        seed_dgt_questions()
        seed_spanish_vocab()
        run_cli()
        return
    
    logger.info("starting_job_agent")

    # Initialize database
    logger.info("initializing_database")
    init_db()

    # Import seed functions and run them
    from src.models import seed_companies, seed_dgt_questions, seed_spanish_vocab
    logger.info("seeding_initial_data")
    seed_companies()
    seed_dgt_questions()
    seed_spanish_vocab()

    # Start scheduler in background
    logger.info("starting_scheduler")
    scheduler.start()

    # Handle shutdown signals
    def shutdown(signum, frame):
        logger.info("shutdown_signal_received")
        scheduler.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Run dashboard (blocks until quit)
    logger.info("starting_dashboard")
    try:
        run_dashboard()
    except KeyboardInterrupt:
        pass
    finally:
        logger.info("stopping_scheduler")
        scheduler.stop()
        logger.info("shutdown_complete")


if __name__ == "__main__":
    main()