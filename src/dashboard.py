"""
Textual TUI Dashboard - 4 tabs: Job Hunting, DGT Learning, Spanish Learning, Application Tracking.
Real-time updates from SQLite database.
"""
import asyncio
from datetime import datetime, date
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, TabbedContent, TabPane, DataTable, Static, Button, Input, Label, ProgressBar
from textual.reactive import reactive
from textual.timer import Timer
from textual.binding import Binding
from rich.text import Text
from rich.table import Table

from src.models import get_db, DB_PATH
from src.scheduler import scheduler


class RefreshableTab(Container):
    """Base class for tabs that auto-refresh."""
    refresh_interval = 30  # seconds

    def on_mount(self):
        self.refresh_timer = self.set_interval(self.refresh_interval, self.refresh_data)
        self.refresh_data()

    def refresh_data(self):
        """Override in subclasses."""
        pass


class JobHuntingTab(RefreshableTab):
    """Tab 1: Job Hunting - Shows fetched jobs, scores, and GO/NO-GO verdicts."""

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(
                Static("📊 Summary", classes="section-title"),
                DataTable(id="summary_table"),
                classes="panel"
            ),
            Vertical(
                Static("🎯 GO Jobs (Ready to Apply)", classes="section-title"),
                DataTable(id="go_jobs_table"),
                classes="panel"
            ),
            Vertical(
                Static("📋 All Recent Jobs", classes="section-title"),
                DataTable(id="all_jobs_table"),
                classes="panel"
            ),
            classes="row"
        )
        yield Horizontal(
            Button("🔄 Fetch Now", id="fetch_now", variant="primary"),
            Button("📥 Export GO Jobs", id="export_go"),
            classes="actions"
        )

    def refresh_data(self):
        conn = get_db()

        # Summary stats
        summary = conn.execute("""
            SELECT
                COUNT(CASE WHEN fetched_at > datetime('now', '-1 day') THEN 1 END) AS fetched_24h,
                COUNT(CASE WHEN js.verdict = 'GO' THEN 1 END) AS go_count,
                COUNT(CASE WHEN js.verdict = 'NO_GO' THEN 1 END) AS no_go_count,
                COUNT(CASE WHEN a.status = 'APPLIED' THEN 1 END) AS applied_count
            FROM jobs j
            LEFT JOIN job_scores js ON j.id = js.job_id
            LEFT JOIN applications a ON j.id = a.job_id
            WHERE j.fetched_at > datetime('now', '-7 days')
        """).fetchone()

        summary_table = self.query_one("#summary_table", DataTable)
        summary_table.clear(columns=True)
        summary_table.add_columns("Metric", "Count")
        summary_table.add_row("Fetched (24h)", str(summary["fetched_24h"]))
        summary_table.add_row("✅ GO", f"[green]{summary['go_count']}[/green]")
        summary_table.add_row("❌ NO_GO", f"[red]{summary['no_go_count']}[/red]")
        summary_table.add_row("📤 Applied", str(summary["applied_count"]))

        # GO Jobs
        go_jobs = conn.execute("""
            SELECT j.title, c.name AS company, j.location, js.score, j.url
            FROM jobs j
            JOIN companies c ON j.company_id = c.id
            JOIN job_scores js ON j.id = js.job_id
            WHERE js.verdict = 'GO'
            ORDER BY js.score DESC, j.fetched_at DESC
            LIMIT 20
        """).fetchall()

        go_table = self.query_one("#go_jobs_table", DataTable)
        go_table.clear(columns=True)
        go_table.add_columns("Title", "Company", "Location", "Score", "URL")
        for job in go_jobs:
            go_table.add_row(job["title"][:40], job["company"], job["location"] or "Remote", f"[green]{job['score']}[/green]", job["url"][:50])

        # All Recent Jobs
        all_jobs = conn.execute("""
            SELECT j.title, c.name AS company, j.location,
                   COALESCE(js.score, 0) AS score,
                   COALESCE(js.verdict, 'PENDING') AS verdict,
                   j.fetched_at
            FROM jobs j
            JOIN companies c ON j.company_id = c.id
            LEFT JOIN job_scores js ON j.id = js.job_id
            WHERE j.fetched_at > datetime('now', '-3 days')
            ORDER BY j.fetched_at DESC
            LIMIT 30
        """).fetchall()

        all_table = self.query_one("#all_jobs_table", DataTable)
        all_table.clear(columns=True)
        all_table.add_columns("Title", "Company", "Location", "Score", "Verdict", "Fetched")
        for job in all_jobs:
            verdict_color = "green" if job["verdict"] == "GO" else "red" if job["verdict"] == "NO_GO" else "yellow"
            all_table.add_row(
                job["title"][:35],
                job["company"],
                job["location"] or "Remote",
                str(job["score"]),
                f"[{verdict_color}]{job['verdict']}[/{verdict_color}]",
                job["fetched_at"][:16]
            )

        conn.close()

    async def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "fetch_now":
            self.notify("Triggering manual fetch for all job workflows...")
            for name in ["mobility_es", "mobility_eu", "marketplace_es", "marketplace_eu", "ett_es"]:
                scheduler.trigger_now(name)
        elif event.button.id == "export_go":
            self.notify("Export feature coming soon")


class DGTLearningTab(RefreshableTab):
    """Tab 2: DGT Learning - Quiz progress, categories, exam simulation."""

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(
                Static("📈 Progress Overview", classes="section-title"),
                DataTable(id="dgt_progress_table"),
                classes="panel"
            ),
            Vertical(
                Static("📚 Categories", classes="section-title"),
                DataTable(id="dgt_categories_table"),
                classes="panel"
            ),
            classes="row"
        )
        yield Horizontal(
            Vertical(
                Static("🎮 Quick Actions", classes="section-title"),
                Button("🏍️ Motorcycle Practice", id="mc_practice", variant="primary"),
                Button("🚗 Car Practice", id="car_practice", variant="primary"),
                Button("📝 Exam Simulation", id="exam_sim", variant="success"),
                Button("🔍 Review Mistakes", id="review_mistakes"),
                classes="panel"
            ),
            Vertical(
                Static("📊 Recent Sessions", classes="section-title"),
                DataTable(id="dgt_sessions_table"),
                classes="panel"
            ),
            classes="row"
        )

    def refresh_data(self):
        conn = get_db()

        # Progress by license type
        progress = conn.execute("""
            SELECT license_type,
                   COUNT(*) AS sessions,
                   AVG(score) AS avg_score,
                   MAX(score) AS best_score,
                   SUM(total_questions) AS total_q,
                   SUM(correct_answers) AS total_correct
            FROM dgt_sessions
            GROUP BY license_type
        """).fetchall()

        prog_table = self.query_one("#dgt_progress_table", DataTable)
        prog_table.clear(columns=True)
        prog_table.add_columns("License", "Sessions", "Avg %", "Best %", "Total Q", "Correct")
        for row in progress:
            prog_table.add_row(
                row["license_type"].title(),
                str(row["sessions"]),
                f"{row['avg_score']:.1f}%",
                f"{row['best_score']:.1f}%",
                str(row["total_q"]),
                str(row["total_correct"])
            )

        # Categories with question counts
        categories = conn.execute("""
            SELECT license_type, category, subcategory,
                   COUNT(*) AS total_questions
            FROM dgt_questions
            WHERE question_text != 'CATEGORY_HEADER'
            GROUP BY license_type, category, subcategory
            ORDER BY license_type, category, subcategory
        """).fetchall()

        cat_table = self.query_one("#dgt_categories_table", DataTable)
        cat_table.clear(columns=True)
        cat_table.add_columns("License", "Category", "Subcategory", "Questions")
        for row in categories:
            cat_table.add_row(row["license_type"].title(), row["category"].replace("_", " ").title(), row["subcategory"].replace("_", " ").title(), str(row["total_questions"]))

        # Recent sessions
        sessions = conn.execute("""
            SELECT license_type, mode, score, total_questions, correct_answers,
                   duration_seconds, started_at
            FROM dgt_sessions
            ORDER BY started_at DESC
            LIMIT 10
        """).fetchall()

        sess_table = self.query_one("#dgt_sessions_table", DataTable)
        sess_table.clear(columns=True)
        sess_table.add_columns("License", "Mode", "Score", "Q", "Correct", "Time", "Date")
        for row in sessions:
            mins = row["duration_seconds"] // 60
            secs = row["duration_seconds"] % 60
            sess_table.add_row(
                row["license_type"].title(),
                row["mode"].title(),
                f"{row['score']:.1f}%",
                str(row["total_questions"]),
                str(row["correct_answers"]),
                f"{mins}m {secs}s",
                row["started_at"][:16]
            )

        conn.close()

    async def on_button_pressed(self, event: Button.Pressed):
        actions = {
            "mc_practice": ("motorcycle", "practice"),
            "car_practice": ("car", "practice"),
            "exam_sim": ("motorcycle", "exam_simulation"),
            "review_mistakes": ("motorcycle", "review"),
        }
        if event.button.id in actions:
            license_type, mode = actions[event.button.id]
            self.notify(f"Starting {mode} for {license_type}... (not implemented yet)")


class SpanishLearningTab(RefreshableTab):
    """Tab 3: Spanish Learning - A1→B2 progress, speaking practice, vocab."""

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(
                Static("📅 Today's Progress", classes="section-title"),
                DataTable(id="spanish_today_table"),
                classes="panel"
            ),
            Vertical(
                Static("🔥 Streak & Stats", classes="section-title"),
                DataTable(id="spanish_streak_table"),
                classes="panel"
            ),
            Vertical(
                Static("📚 Vocab by Level", classes="section-title"),
                DataTable(id="spanish_vocab_table"),
                classes="panel"
            ),
            classes="row"
        )
        yield Horizontal(
            Vertical(
                Static("🎯 Practice Sessions", classes="section-title"),
                Button("🗣️ Speaking Practice", id="speaking_practice", variant="primary"),
                Button("👂 Listening", id="listening_practice"),
                Button("📖 Reading", id="reading_practice"),
                Button("✍️ Writing", id="writing_practice"),
                Button("🔤 Vocab Review", id="vocab_review", variant="success"),
                classes="panel"
            ),
            Vertical(
                Static("📋 Recent Sessions", classes="section-title"),
                DataTable(id="spanish_sessions_table"),
                classes="panel"
            ),
            classes="row"
        )

    def refresh_data(self):
        conn = get_db()

        # Today's progress
        today = date.today().isoformat()
        today_progress = conn.execute("SELECT * FROM spanish_progress WHERE date = ?", (today,)).fetchone()

        today_table = self.query_one("#spanish_today_table", DataTable)
        today_table.clear(columns=True)
        today_table.add_columns("Metric", "Value")
        if today_progress:
            today_table.add_row("Speaking (min)", str(today_progress["speaking_minutes"]))
            today_table.add_row("Vocab Reviewed", str(today_progress["vocab_reviewed"]))
            today_table.add_row("New Words", str(today_progress["new_words_learned"]))
            today_table.add_row("Grammar Exercises", str(today_progress["grammar_exercises"]))
            today_table.add_row("Streak (days)", f"🔥 {today_progress['streak_days']}")
        else:
            today_table.add_row("No data yet", "Start a session!")

        # Streak & overall stats
        streak = conn.execute("""
            SELECT MAX(streak_days) AS max_streak,
                   SUM(speaking_minutes) AS total_speaking,
                   SUM(vocab_reviewed) AS total_vocab,
                   SUM(new_words_learned) AS total_new,
                   COUNT(*) AS active_days
            FROM spanish_progress
        """).fetchone()

        streak_table = self.query_one("#spanish_streak_table", DataTable)
        streak_table.clear(columns=True)
        streak_table.add_columns("Metric", "Value")
        streak_table.add_row("Max Streak", f"🔥 {streak['max_streak']} days")
        streak_table.add_row("Total Speaking", f"{streak['total_speaking']} min")
        streak_table.add_row("Vocab Reviewed", str(streak['total_vocab']))
        streak_table.add_row("New Words Learned", str(streak['total_new']))
        streak_table.add_row("Active Days", str(streak['active_days']))

        # Vocab by level
        vocab = conn.execute("""
            SELECT level, category, COUNT(*) AS count
            FROM spanish_vocab
            GROUP BY level, category
            ORDER BY level, category
        """).fetchall()

        vocab_table = self.query_one("#spanish_vocab_table", DataTable)
        vocab_table.clear(columns=True)
        vocab_table.add_columns("Level", "Category", "Words")
        for row in vocab:
            vocab_table.add_row(row["level"], row["category"].replace("_", " ").title(), str(row["count"]))

        # Recent sessions
        sessions = conn.execute("""
            SELECT session_type, level, duration_seconds,
                   exercises_completed, correct_count, total_count,
                   started_at
            FROM spanish_sessions
            ORDER BY started_at DESC
            LIMIT 10
        """).fetchall()

        sess_table = self.query_one("#spanish_sessions_table", DataTable)
        sess_table.clear(columns=True)
        sess_table.add_columns("Type", "Level", "Duration", "Exercises", "Accuracy", "Date")
        for row in sessions:
            mins = row["duration_seconds"] // 60
            acc = f"{row['correct_count']}/{row['total_count']}" if row['total_count'] > 0 else "N/A"
            sess_table.add_row(
                row["session_type"].title(),
                row["level"],
                f"{mins}m",
                str(row["exercises_completed"]),
                acc,
                row["started_at"][:16]
            )

        conn.close()

    async def on_button_pressed(self, event: Button.Pressed):
        practice_types = {
            "speaking_practice": "speaking",
            "listening_practice": "listening",
            "reading_practice": "reading",
            "writing_practice": "writing",
            "vocab_review": "vocab",
        }
        if event.button.id in practice_types:
            self.notify(f"Starting {practice_types[event.button.id]} practice... (not implemented yet)")


class ApplicationTrackingTab(RefreshableTab):
    """Tab 4: Application Tracking - All applications, status, follow-ups."""

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(
                Static("📊 Application Status", classes="section-title"),
                DataTable(id="app_status_table"),
                classes="panel"
            ),
            Vertical(
                Static("⏰ Upcoming Follow-ups", classes="section-title"),
                DataTable(id="followup_table"),
                classes="panel"
            ),
            classes="row"
        )
        yield Horizontal(
            Vertical(
                Static("📋 All Applications", classes="section-title"),
                DataTable(id="all_apps_table"),
                classes="panel"
            ),
            Vertical(
                Static("🎯 Actions", classes="section-title"),
                Button("➕ Add Manual Application", id="add_manual", variant="primary"),
                Button("🔄 Refresh Status", id="refresh_status"),
                Button("📧 Send Follow-up", id="send_followup"),
                Button("📊 Export CSV", id="export_csv"),
                classes="panel"
            ),
            classes="row"
        )

    def refresh_data(self):
        conn = get_db()

        # Status summary
        status = conn.execute("""
            SELECT status, COUNT(*) AS count
            FROM applications
            GROUP BY status
            ORDER BY count DESC
        """).fetchall()

        status_table = self.query_one("#app_status_table", DataTable)
        status_table.clear(columns=True)
        status_table.add_columns("Status", "Count")
        colors = {
            "NEW": "yellow", "APPLIED": "blue", "INTERVIEW": "cyan",
            "OFFER": "green", "REJECTED": "red", "WITHDRAWN": "gray"
        }
        for row in status:
            color = colors.get(row["status"], "white")
            status_table.add_row(f"[{color}]{row['status']}[/{color}]", str(row["count"]))

        # Upcoming follow-ups
        followups = conn.execute("""
            SELECT a.id, j.title, c.name AS company, a.follow_up_date,
                   a.status, julianday(a.follow_up_date) - julianday('now') AS days_left
            FROM applications a
            JOIN jobs j ON a.job_id = j.id
            JOIN companies c ON j.company_id = c.id
            WHERE a.follow_up_date IS NOT NULL
              AND a.follow_up_date >= date('now')
              AND a.status NOT IN ('OFFER', 'REJECTED', 'WITHDRAWN')
            ORDER BY a.follow_up_date
            LIMIT 10
        """).fetchall()

        fu_table = self.query_one("#followup_table", DataTable)
        fu_table.clear(columns=True)
        fu_table.add_columns("Job Title", "Company", "Follow-up", "Days Left", "Status")
        for row in followups:
            days = int(row["days_left"])
            color = "red" if days <= 1 else "yellow" if days <= 3 else "green"
            fu_table.add_row(
                row["title"][:35],
                row["company"],
                row["follow_up_date"],
                f"[{color}]{days}d[/{color}]",
                row["status"]
            )

        # All applications
        apps = conn.execute("""
            SELECT a.id, j.title, c.name AS company, j.location,
                   a.status, a.applied_at, a.follow_up_date
            FROM applications a
            JOIN jobs j ON a.job_id = j.id
            JOIN companies c ON j.company_id = c.id
            ORDER BY a.applied_at DESC NULLS LAST, a.created_at DESC
            LIMIT 30
        """).fetchall()

        apps_table = self.query_one("#all_apps_table", DataTable)
        apps_table.clear(columns=True)
        apps_table.add_columns("ID", "Title", "Company", "Location", "Status", "Applied", "Follow-up")
        for row in apps:
            color = colors.get(row["status"], "white")
            apps_table.add_row(
                str(row["id"]),
                row["title"][:30],
                row["company"],
                row["location"] or "Remote",
                f"[{color}]{row['status']}[/{color}]",
                row["applied_at"][:10] if row["applied_at"] else "—",
                row["follow_up_date"] or "—"
            )

        conn.close()

    async def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "refresh_status":
            self.notify("Checking application statuses... (not implemented yet)")
        elif event.button.id == "add_manual":
            self.notify("Manual application entry... (not implemented yet)")


class JobAgentDashboard(App):
    """Main dashboard application with 4 tabs."""

    CSS = """
    Screen {
        background: $surface;
    }
    .row {
        height: 1fr;
    }
    .panel {
        border: solid $primary;
        padding: 1;
        margin: 1;
        height: 1fr;
    }
    .section-title {
        text-style: bold;
        color: $primary;
        margin-bottom: 1;
    }
    .actions {
        height: auto;
        padding: 1;
        margin: 1;
    }
    DataTable {
        height: 1fr;
    }
    DataTable > .datatable--header {
        background: $primary;
        color: $surface;
    }
    Button {
        margin: 0 1;
        min-width: 20;
    }
    TabbedContent {
        height: 1fr;
    }
    TabPane {
        padding: 0;
    }
    """

    BINDINGS = [
        Binding("r", "refresh", "Refresh", show=True),
        Binding("f", "fetch_now", "Fetch Jobs", show=True),
        Binding("q", "quit", "Quit", show=True),
        Binding("left", "previous_tab", "Prev Tab", show=True),
        Binding("right", "next_tab", "Next Tab", show=True),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        tabs = TabbedContent(id="main_tabs")
        yield tabs
        yield Footer()

    def on_mount(self):
        tabs = self.query_one("#main_tabs", TabbedContent)
        tabs.add_pane("Job Hunting", JobHuntingTab(), id="tab_jobs")
        tabs.add_pane("DGT Learning", DGTLearningTab(), id="tab_dgt")
        tabs.add_pane("Spanish Learning", SpanishLearningTab(), id="tab_spanish")
        tabs.add_pane("Applications", ApplicationTrackingTab(), id="tab_apps")

    def action_previous_tab(self):
        tabs = self.query_one("#main_tabs", TabbedContent)
        tabs.action_previous_tab()

    def action_next_tab(self):
        tabs = self.query_one("#main_tabs", TabbedContent)
        tabs.action_next_tab()

    def action_refresh(self):
        """Refresh current tab."""
        tabbed = self.query_one(TabbedContent)
        active = tabbed.active_pane
        if hasattr(active, 'refresh_data'):
            active.refresh_data()
            self.notify("Refreshed!")

    def action_fetch_now(self):
        """Trigger manual job fetch."""
        for name in ["mobility_es", "mobility_eu", "marketplace_es", "marketplace_eu", "ett_es"]:
            scheduler.trigger_now(name)
        self.notify("Manual fetch triggered for all job workflows!")

    def on_mount(self):
        self.title = "🤖 Job & Learning Dashboard"
        self.sub_title = "Press R to refresh | F to fetch jobs | 1-4 for tabs | Q to quit"


def run_dashboard():
    """Entry point for dashboard."""
    app = JobAgentDashboard()
    app.run()


if __name__ == "__main__":
    run_dashboard()