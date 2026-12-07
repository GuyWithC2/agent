"""
SQLite Database Models & Schema
All tables for jobs, applications, DGT, Spanish learning, and progress tracking.
"""
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional
import json

DB_PATH = Path("data/app.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SCHEMA = """
-- Core job hunting tables
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    display_name TEXT,
    career_url TEXT,
    region TEXT,           -- ES, EU, Global
    category TEXT,         -- mobility, marketplace, ett
    selector_config TEXT,  -- JSON: CSS/XPath selectors for parsing
    is_active BOOLEAN DEFAULT 1,
    last_fetched TIMESTAMP,
    fetch_error_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER REFERENCES companies(id),
    external_id TEXT,           -- ID from source
    title TEXT NOT NULL,
    description TEXT,
    url TEXT UNIQUE NOT NULL,
    location TEXT,
    region TEXT,                -- ES, EU, Remote
    workplace_type TEXT,        -- remote, hybrid, onsite
    salary_min INTEGER,
    salary_max INTEGER,
    currency TEXT DEFAULT 'EUR',
    experience_min INTEGER,
    experience_max INTEGER,
    skills TEXT,                -- JSON array
    posted_date TIMESTAMP,
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    raw_data TEXT,              -- JSON: original response
    UNIQUE(company_id, external_id)
);

CREATE TABLE IF NOT EXISTS job_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
    score INTEGER,              -- 0-100
    rule_score INTEGER,         -- Deterministic filter score
    vector_score REAL,          -- Semantic similarity 0-1
    llm_score INTEGER,          -- LLM assessment
    verdict TEXT,               -- GO, NO_GO, REVIEW
    reasoning TEXT,             -- Why this score
    matched_skills TEXT,        -- JSON array
    missing_skills TEXT,        -- JSON array
    tailored_resume TEXT,       -- Tailored resume text
    cover_letter TEXT,          -- Generated cover letter
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id)
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT DEFAULT 'NEW',  -- NEW, APPLIED, INTERVIEW, OFFER, REJECTED, WITHDRAWN
    applied_at TIMESTAMP,
    response_at TIMESTAMP,
    notes TEXT,
    tailor_version INTEGER,     -- Which tailored resume was used
    follow_up_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- DGT Learning tables
CREATE TABLE IF NOT EXISTS dgt_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    license_type TEXT,          -- motorcycle, car
    category TEXT,              -- road_signs, roundabouts, right_of_way, etc.
    subcategory TEXT,           -- crossways, speed_limits, etc.
    question_text TEXT NOT NULL,
    options TEXT,               -- JSON array
    correct_answer INTEGER,     -- Index of correct option
    explanation TEXT,
    image_url TEXT,
    difficulty INTEGER DEFAULT 1,  -- 1-3
    source_url TEXT,
    is_official BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dgt_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    license_type TEXT,
    mode TEXT,                  -- practice, exam_simulation, review
    total_questions INTEGER,
    correct_answers INTEGER,
    score REAL,                 -- Percentage
    duration_seconds INTEGER,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dgt_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES dgt_sessions(id) ON DELETE CASCADE,
    question_id INTEGER REFERENCES dgt_questions(id),
    user_answer INTEGER,
    is_correct BOOLEAN,
    time_seconds INTEGER,
    answered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Spanish Learning tables
CREATE TABLE IF NOT EXISTS spanish_vocab (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spanish TEXT NOT NULL,
    english TEXT NOT NULL,
    category TEXT,              -- verbs, nouns, adjectives, phrases, etc.
    subcategory TEXT,           -- er_ir_ar, articles, questions, etc.
    level TEXT,                 -- A1, A2, B1, B2
    gender TEXT,                -- m, f, n (for nouns)
    conjugation TEXT,           -- JSON for verbs
    example_sentence TEXT,
    audio_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS spanish_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_type TEXT,          -- speaking, listening, reading, writing, vocab
    level TEXT,                 -- A1, A2, B1, B2
    duration_seconds INTEGER,
    exercises_completed INTEGER,
    correct_count INTEGER,
    total_count INTEGER,
    notes TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS spanish_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE UNIQUE,
    speaking_minutes INTEGER DEFAULT 0,
    vocab_reviewed INTEGER DEFAULT 0,
    new_words_learned INTEGER DEFAULT 0,
    grammar_exercises INTEGER DEFAULT 0,
    streak_days INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Event log for debugging & progress views
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow TEXT NOT NULL,     -- mobility_es, marketplace_es, dgt_learning, etc.
    event_type TEXT NOT NULL,   -- fetch_start, fetch_complete, score_complete, applied, quiz_complete, etc.
    entity_type TEXT,           -- job, application, question, session
    entity_id INTEGER,
    message TEXT,
    details TEXT,               -- JSON
    level TEXT DEFAULT 'INFO',  -- DEBUG, INFO, WARNING, ERROR
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Connector health monitoring
CREATE TABLE IF NOT EXISTS connector_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connector_name TEXT UNIQUE NOT NULL,
    last_success TIMESTAMP,
    last_failure TIMESTAMP,
    consecutive_failures INTEGER DEFAULT 0,
    total_fetches INTEGER DEFAULT 0,
    successful_fetches INTEGER DEFAULT 0,
    avg_response_time_ms REAL,
    last_error TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Progress materialized views (refreshed by scheduler)
CREATE VIEW IF NOT EXISTS daily_job_progress AS
SELECT
    date(e.created_at) AS day,
    e.workflow,
    COUNT(CASE WHEN e.event_type = 'fetch_complete' THEN 1 END) AS fetched,
    COUNT(CASE WHEN e.event_type = 'score_complete' AND json_extract(e.details, '$.verdict') = 'GO' THEN 1 END) AS go_count,
    COUNT(CASE WHEN e.event_type = 'score_complete' AND json_extract(e.details, '$.verdict') = 'NO_GO' THEN 1 END) AS no_go_count,
    COUNT(CASE WHEN e.event_type = 'applied' THEN 1 END) AS applied
FROM events e
WHERE e.workflow LIKE '%mobility%' OR e.workflow LIKE '%marketplace%' OR e.workflow LIKE '%ett%'
GROUP BY day, e.workflow
ORDER BY day DESC, e.workflow;

CREATE VIEW IF NOT EXISTS daily_dgt_progress AS
SELECT
    date(ds.started_at) AS day,
    ds.license_type,
    COUNT(*) AS sessions,
    AVG(ds.score) AS avg_score,
    SUM(ds.total_questions) AS total_questions,
    SUM(ds.correct_answers) AS total_correct
FROM dgt_sessions ds
GROUP BY day, ds.license_type
ORDER BY day DESC;

CREATE VIEW IF NOT EXISTS daily_spanish_progress AS
SELECT
    sp.date,
    sp.speaking_minutes,
    sp.vocab_reviewed,
    sp.new_words_learned,
    sp.grammar_exercises,
    sp.streak_days,
    (SELECT COUNT(*) FROM spanish_sessions ss WHERE date(ss.started_at) = sp.date) AS sessions
FROM spanish_progress sp
ORDER BY sp.date DESC;

CREATE VIEW IF NOT EXISTS application_summary AS
SELECT
    a.status,
    COUNT(*) AS count,
    MIN(a.applied_at) AS earliest,
    MAX(a.applied_at) AS latest
FROM applications a
JOIN jobs j ON a.job_id = j.id
GROUP BY a.status;

CREATE VIEW IF NOT EXISTS upcoming_followups AS
SELECT
    a.id,
    j.title,
    j.company_id,
    c.name AS company_name,
    a.follow_up_date,
    a.status,
    julianday(a.follow_up_date) - julianday('now') AS days_until
FROM applications a
JOIN jobs j ON a.job_id = j.id
JOIN companies c ON j.company_id = c.id
WHERE a.follow_up_date IS NOT NULL
  AND a.follow_up_date >= date('now')
  AND a.status NOT IN ('OFFER', 'REJECTED', 'WITHDRAWN')
ORDER BY a.follow_up_date;

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company_id);
CREATE INDEX IF NOT EXISTS idx_jobs_region ON jobs(region);
CREATE INDEX IF NOT EXISTS idx_jobs_fetched ON jobs(fetched_at);
CREATE INDEX IF NOT EXISTS idx_scores_job ON job_scores(job_id);
CREATE INDEX IF NOT EXISTS idx_scores_verdict ON job_scores(verdict);
CREATE INDEX IF NOT EXISTS idx_applications_job ON applications(job_id);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_events_workflow ON events(workflow);
CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
CREATE INDEX IF NOT EXISTS idx_dgt_questions_category ON dgt_questions(category);
CREATE INDEX IF NOT EXISTS idx_spanish_vocab_level ON spanish_vocab(level);
"""


def get_db() -> sqlite3.Connection:
    """Get database connection with row factory."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def init_db():
    """Initialize database with schema."""
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


def seed_companies():
    """Seed initial company data for mobility companies in Spain."""
    conn = get_db()
    companies = [
        ("glovo", "Glovo", "https://careers.glovoapp.com", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("uber_eats", "Uber Eats", "https://www.uber.com/careers/list/", "ES", "mobility", '{"list": ".job-tile", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("cabify", "Cabify", "https://jobs.cabify.com", "ES", "mobility", '{"list": ".position", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("stuart", "Stuart", "https://stuart.com/careers/", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("just_eat_takeaway", "Just Eat Takeaway", "https://careers.justeattakeaway.com", "ES", "mobility", '{"list": ".job-item", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("deliveroo", "Deliveroo", "https://deliveroo.applytojob.com", "ES", "mobility", '{"list": ".job", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("getir", "Getir", "https://getir.careers", "ES", "mobility", '{"list": ".position", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("gorillas", "Gorillas", "https://gorillas.io/careers", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("freenow", "Freenow", "https://careers.freenow.com", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("blacklane", "Blacklane", "https://careers.blacklane.com", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("bolt", "Bolt", "https://bolt.eu/careers/", "ES", "mobility", '{"list": ".job-item", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("heetch", "Heetch", "https://heetch.com/careers/", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("wolt", "Wolt", "https://wolt.com/careers/", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("flink", "Flink", "https://flink.com/careers/", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("blablacar", "BlaBlaCar", "https://www.blablacar.com/jobs", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("uber", "Uber", "https://www.uber.com/careers/", "ES", "mobility", '{"list": ".job-tile", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("lyft", "Lyft", "https://www.lyft.com/careers", "ES", "mobility", '{"list": ".job-tile", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("via", "Via", "https://ridewithvia.com/careers/", "ES", "mobility", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("infojobs", "InfoJobs", "https://www.infojobs.net", "ES", "marketplace", '{"list": ".job-card", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("linkedin", "LinkedIn Jobs", "https://www.linkedin.com/jobs", "ES", "marketplace", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("tecnoempleo", "Tecnoempleo", "https://www.tecnoempleo.com", "ES", "marketplace", '{"list": ".job-item", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("malt", "Malt", "https://www.malt.es", "ES", "marketplace", '{"list": ".project-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("randstad", "Randstad", "https://www.randstad.es", "ES", "ett", '{"list": ".job-offer", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("adecco", "Adecco", "https://www.adecco.es", "ES", "ett", '{"list": ".job-card", "title": "h3", "link": "a@href", "location": ".location"}'),
        ("manpower", "Manpower", "https://www.manpower.es", "ES", "ett", '{"list": ".job-item", "title": "h2", "link": "a@href", "location": ".location"}'),
        ("ett_catalunya", "ETT Catalunya", "https://www.ettcatalunya.com", "ES", "ett", '{"list": ".oferta", "title": "h3", "link": "a@href", "location": ".location"}'),
    ]
    for c in companies:
        conn.execute("""
            INSERT OR IGNORE INTO companies (name, display_name, career_url, region, category, selector_config)
            VALUES (?, ?, ?, ?, ?, ?)
        """, c)
    conn.commit()
    conn.close()
    print("Companies seeded")


def seed_dgt_questions():
    """Seed DGT question categories structure."""
    conn = get_db()
    categories = [
        ("motorcycle", "road_signs", "warning_signs", "Señales de peligro", 1),
        ("motorcycle", "road_signs", "regulatory_signs", "Señales de obligación", 1),
        ("motorcycle", "road_signs", "information_signs", "Señales de información", 1),
        ("motorcycle", "crossways_roundabouts", "roundabouts", "Glorietas", 1),
        ("motorcycle", "crossways_roundabouts", "crossways", "Cruces", 1),
        ("motorcycle", "right_of_way", "priority", "Prioridad de paso", 1),
        ("motorcycle", "size_weight_speed", "speed_limits", "Límites de velocidad", 1),
        ("motorcycle", "size_weight_speed", "dimensions", "Dimensiones y pesos", 1),
        ("motorcycle", "safety_signs", "helmet_lights", "Casco y luces", 1),
        ("car", "road_signs", "warning_signs", "Señales de peligro", 1),
        ("car", "road_signs", "regulatory_signs", "Señales de obligación", 1),
        ("car", "road_signs", "information_signs", "Señales de información", 1),
        ("car", "crossways_roundabouts", "roundabouts", "Glorietas", 1),
        ("car", "crossways_roundabouts", "crossways", "Cruces", 1),
        ("car", "right_of_way", "priority", "Prioridad de paso", 1),
        ("car", "size_weight_speed", "speed_limits", "Límites de velocidad", 1),
        ("car", "size_weight_speed", "dimensions", "Dimensiones y pesos", 1),
        ("car", "safety_signs", "seatbelt_alcohol", "Cinturón y alcohol", 1),
    ]
    for cat in categories:
        conn.execute("""
            INSERT OR IGNORE INTO dgt_questions (license_type, category, subcategory, question_text, options, correct_answer, explanation, difficulty, is_official)
            VALUES (?, ?, ?, 'CATEGORY_HEADER', '[]', -1, ?, ?, 1)
        """, (cat[0], cat[1], cat[2], cat[3], cat[4]))
    conn.commit()
    conn.close()
    print("DGT categories seeded")


def seed_spanish_vocab():
    """Seed Spanish vocabulary from user's known topics."""
    conn = get_db()
    vocab = [
        # ER/IR/AR verbs
        ("hablar", "to speak", "verbs", "ar_verbs", "A1", None, '{"present": {"yo": "hablo", "tú": "hablas", "él": "habla", "nosotros": "hablamos", "vosotros": "habláis", "ellos": "hablan"}}', "Hablo español", None),
        ("comer", "to eat", "verbs", "er_verbs", "A1", None, '{"present": {"yo": "como", "tú": "comes", "él": "come", "nosotros": "comemos", "vosotros": "coméis", "ellos": "comen"}}', "Como manzanas", None),
        ("vivir", "to live", "verbs", "ir_verbs", "A1", None, '{"present": {"yo": "vivo", "tú": "vives", "él": "vive", "nosotros": "vivimos", "vosotros": "vivís", "ellos": "viven"}}', "Vivo en Barcelona", None),
        # Articles
        ("un", "a/an (masc)", "articles", "indefinite", "A1", "m", None, "Un libro", None),
        ("una", "a/an (fem)", "articles", "indefinite", "A1", "f", None, "Una casa", None),
        ("el", "the (masc)", "articles", "definite", "A1", "m", None, "El coche", None),
        ("la", "the (fem)", "articles", "definite", "A1", "f", None, "La mesa", None),
        ("los", "the (masc pl)", "articles", "definite", "A1", "m", None, "Los libros", None),
        ("las", "the (fem pl)", "articles", "definite", "A1", "f", None, "Las casas", None),
        # Question words
        ("qué", "what", "questions", "question_words", "A1", None, None, "¿Qué haces?", None),
        ("quién", "who", "questions", "question_words", "A1", None, None, "¿Quién es?", None),
        ("dónde", "where", "questions", "question_words", "A1", None, None, "¿Dónde vives?", None),
        ("cómo", "how", "questions", "question_words", "A1", None, None, "¿Cómo estás?", None),
        ("cuál", "which", "questions", "question_words", "A1", None, None, "¿Cuál prefieres?", None),
        ("cuánto", "how much", "questions", "question_words", "A1", "m", None, "¿Cuánto cuesta?", None),
        ("cuánta", "how much (fem)", "questions", "question_words", "A1", "f", None, "¿Cuánta agua?", None),
        ("cuántos", "how many (masc pl)", "questions", "question_words", "A1", "m", None, "¿Cuántos libros?", None),
        ("cuántas", "how many (fem pl)", "questions", "question_words", "A1", "f", None, "¿Cuántas casas?", None),
        # Ser/Estar irregulars
        ("ser", "to be (permanent)", "verbs", "irregular_ser", "A1", None, '{"present": {"yo": "soy", "tú": "eres", "él": "es", "nosotros": "somos", "vosotros": "sois", "ellos": "son"}}', "Soy ingeniero", None),
        ("estar", "to be (temporary)", "verbs", "irregular_estar", "A1", None, '{"present": {"yo": "estoy", "tú": "estás", "él": "está", "nosotros": "estamos", "vosotros": "estáis", "ellos": "están"}}', "Estoy bien", None),
        # Hace, hoy, mucho, más, muy
        ("hace", "ago / makes", "time", "hace", "A1", None, None, "Hace dos días", None),
        ("hoy", "today", "time", "hoy", "A1", None, None, "Hoy trabajo", None),
        ("mucho", "a lot / much", "quantity", "mucho", "A1", None, None, "Mucho trabajo", None),
        ("más", "more", "quantity", "mas", "A1", None, None, "Más dinero", None),
        ("muy", "very", "intensifier", "muy", "A1", None, None, "Muy bien", None),
        # Months
        ("enero", "January", "time", "months", "A1", "m", None, "En enero", None),
        ("febrero", "February", "time", "months", "A1", "m", None, "En febrero", None),
        ("marzo", "March", "time", "months", "A1", "m", None, "En marzo", None),
        ("abril", "April", "time", "months", "A1", "m", None, "En abril", None),
        ("mayo", "May", "time", "months", "A1", "m", None, "En mayo", None),
        ("junio", "June", "time", "months", "A1", "m", None, "En junio", None),
        ("julio", "July", "time", "months", "A1", "m", None, "En julio", None),
        ("agosto", "August", "time", "months", "A1", "m", None, "En agosto", None),
        ("septiembre", "September", "time", "months", "A1", "m", None, "En septiembre", None),
        ("octubre", "October", "time", "months", "A1", "m", None, "En octubre", None),
        ("noviembre", "November", "time", "months", "A1", "m", None, "En noviembre", None),
        ("diciembre", "December", "time", "months", "A1", "m", None, "En diciembre", None),
        # Days
        ("lunes", "Monday", "time", "days", "A1", "m", None, "El lunes", None),
        ("martes", "Tuesday", "time", "days", "A1", "m", None, "El martes", None),
        ("miércoles", "Wednesday", "time", "days", "A1", "m", None, "El miércoles", None),
        ("jueves", "Thursday", "time", "days", "A1", "m", None, "El jueves", None),
        ("viernes", "Friday", "time", "days", "A1", "m", None, "El viernes", None),
        ("sábado", "Saturday", "time", "days", "A1", "m", None, "El sábado", None),
        ("domingo", "Sunday", "time", "days", "A1", "m", None, "El domingo", None),
        # Counting
        ("uno", "one", "numbers", "counting", "A1", "m", None, "Uno, dos, tres", None),
        ("dos", "two", "numbers", "counting", "A1", None, None, "Dos libros", None),
        ("tres", "three", "numbers", "counting", "A1", None, None, "Tres casas", None),
    ]
    for v in vocab:
        conn.execute("""
            INSERT OR IGNORE INTO spanish_vocab (spanish, english, category, subcategory, level, gender, conjugation, example_sentence, audio_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, v)
    conn.commit()
    conn.close()
    print("Spanish vocab seeded")


def log_event(workflow: str, event_type: str, entity_type: str, entity_id: int,
              message: str, details: dict = None, level: str = "INFO"):
    """Log event to database - used by workflows."""
    conn = get_db()
    conn.execute("""
        INSERT INTO events (workflow, event_type, entity_type, entity_id, message, details, level)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (workflow, event_type, entity_type, entity_id, message,
          json.dumps(details) if details else None, level))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    seed_companies()
    seed_dgt_questions()
    seed_spanish_vocab()
    print("Database fully initialized!")