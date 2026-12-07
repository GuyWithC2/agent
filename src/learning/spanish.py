"""
Spanish Learning Module - A1→B2 curriculum, speaking practice, vocab review.
Based on user's known topics: Paul Mini Course series progress.
"""
import json
import random
import structlog
from datetime import date, datetime
from typing import List, Dict, Any

from src.models import get_db

logger = structlog.get_logger()


# CEFR Curriculum Structure
CEFR_CURRICULUM = {
    "A1": {
        "grammar": [
            "present_regular_ar_er_ir",
            "present_irregular_ser_estar",
            "present_irregular_hacer_tener",
            "gender_number_articles",
            "adjective_agreement",
            "basic_prepositions",
            "question_words",
            "there_is_there_are",
            "gustar_type_verbs",
            "present_progressive",
        ],
        "vocab": [
            "greetings_farewells",
            "personal_info",
            "numbers_1_100",
            "days_months_seasons",
            "time_clock",
            "family_relationships",
            "food_drinks",
            "daily_routine",
            "house_rooms",
            "clothing_colors",
        ],
        "speaking": [
            "introduce_self",
            "ask_basic_questions",
            "describe_routine",
            "order_food",
            "shop_basic",
        ],
    },
    "A2": {
        "grammar": [
            "preterite_regular",
            "preterite_irregular",
            "imperfect_regular",
            "imperfect_irregular",
            "preterite_vs_imperfect",
            "future_ir_a_infinitive",
            "direct_indirect_objects",
            "reflexive_verbs",
            "comparatives_superlatives",
            "por_vs_para",
        ],
        "vocab": [
            "travel_transport",
            "health_body",
            "shopping_money",
            "weather_climate",
            "past_experiences",
            "future_plans",
            "feelings_emotions",
            "technology_internet",
            "work_professions",
            "holidays_traditions",
        ],
        "speaking": [
            "describe_past_events",
            "talk_future_plans",
            "express_opinions",
            "handle_travel_situations",
            "describe_people_places",
        ],
    },
    "B1": {
        "grammar": [
            "present_subjunctive",
            "subjunctive_weir",  # Wish, Emotion, Impersonal, Request, Doubt
            "past_subjunctive",
            "conditional",
            "perfect_tenses",
            "passive_voice",
            "reported_speech",
            "relative_clauses",
            "connectors_discourse",
        ],
        "vocab": [
            "abstract_concepts",
            "news_media",
            "environment_society",
            "culture_arts",
            "technology_science",
            "economics_politics",
            "idioms_expressions",
            "formal_register",
        ],
        "speaking": [
            "express_hypotheses",
            "debate_opinions",
            "narrate_detailed_stories",
            "handle_complications",
            "formal_presentations",
        ],
    },
    "B2": {
        "grammar": [
            "advanced_subjunctive",
            "nuanced_conditionals",
            "complex_sentence_structure",
            "stylistic_variation",
        ],
        "vocab": [
            "specialized_topics",
            "academic_professional",
            "literary_language",
        ],
        "speaking": [
            "fluent_spontaneous",
            "complex_argumentation",
            "native_like_interaction",
        ],
    },
}


# User's known topics (from requirements)
USER_KNOWN = {
    "verbs": ["hablar", "comer", "vivir", "ser", "estar", "hacer", "tener", "ir"],
    "grammar": [
        "present_regular_ar_er_ir",
        "present_irregular_ser_estar",
        "present_irregular_hacer",
        "gender_number_articles",
        "question_words",
    ],
    "vocab": [
        "days_months_seasons",
        "numbers_1_100",
        "basic_greetings",
    ],
    "phrases": [
        "hace + time",
        "hoy",
        "mucho / muy",
        "más",
    ],
}

# A1/A2 Starter Vocabulary (30+ entries)
STARTER_VOCAB = [
    # Greetings & Basics
    ("hola", "hello", "greetings_farewells", "basic_greetings", "A1", None, None, "Hola, ¿cómo estás?", None),
    ("adiós", "goodbye", "greetings_farewells", "basic_greetings", "A1", None, None, "Adiós, hasta luego.", None),
    ("gracias", "thank you", "greetings_farewells", "basic_greetings", "A1", None, None, "Gracias por tu ayuda.", None),
    ("por favor", "please", "greetings_farewells", "basic_greetings", "A1", None, None, "Un café, por favor.", None),
    ("sí", "yes", "greetings_farewells", "basic_greetings", "A1", None, None, "Sí, quiero.", None),
    ("no", "no", "greetings_farewells", "basic_greetings", "A1", None, None, "No, gracias.", None),
    # Personal Info
    ("yo", "I", "personal_info", "pronouns", "A1", None, None, "Yo soy ingeniero.", None),
    ("tú", "you", "personal_info", "pronouns", "A1", None, None, "¿Tú qué haces?", None),
    ("él", "he", "personal_info", "pronouns", "A1", None, None, "Él trabaja.", None),
    ("ella", "she", "personal_info", "pronouns", "A1", None, None, "Ella estudia.", None),
    ("nosotros", "we", "personal_info", "pronouns", "A1", None, None, "Nosotros comemos.", None),
    # Verbs (ER/IR/AR)
    ("hablar", "to speak", "verbs", "ar_verbs", "A1", None, '{"present": {"yo": "hablo", "tú": "hablas", "él": "habla", "nosotros": "hablamos", "vosotros": "habláis", "ellos": "hablan"}}', "Hablo español", None),
    ("comer", "to eat", "verbs", "er_verbs", "A1", None, '{"present": {"yo": "como", "tú": "comes", "él": "come", "nosotros": "comemos", "vosotros": "coméis", "ellos": "comen"}}', "Como manzanas", None),
    ("vivir", "to live", "verbs", "ir_verbs", "A1", None, '{"present": {"yo": "vivo", "tú": "vives", "él": "vive", "nosotros": "vivimos", "vosotros": "vivís", "ellos": "viven"}}', "Vivo en Barcelona", None),
    ("ser", "to be (permanent)", "verbs", "irregular_ser", "A1", None, '{"present": {"yo": "soy", "tú": "eres", "él": "es", "nosotros": "somos", "vosotros": "sois", "ellos": "son"}}', "Soy ingeniero", None),
    ("estar", "to be (temporary)", "verbs", "irregular_estar", "A1", None, '{"present": {"yo": "estoy", "tú": "estás", "él": "está", "nosotros": "estamos", "vosotros": "estáis", "ellos": "están"}}', "Estoy bien", None),
    ("hacer", "to do/make", "verbs", "irregular_hacer", "A1", None, '{"present": {"yo": "hago", "tú": "haces", "él": "hace", "nosotros": "hacemos", "vosotros": "hacéis", "ellos": "hacen"}}', "Hago ejercicio", None),
    ("tener", "to have", "verbs", "irregular_tener", "A1", None, '{"present": {"yo": "tengo", "tú": "tienes", "él": "tiene", "nosotros": "tenemos", "vosotros": "tenéis", "ellos": "tienen"}}', "Tengo trabajo", None),
    ("ir", "to go", "verbs", "irregular_ir", "A1", None, '{"present": {"yo": "voy", "tú": "vas", "él": "va", "nosotros": "vamos", "vosotros": "vais", "ellos": "van"}}', "Voy a Barcelona", None),
    # Articles
    ("un", "a/an (masc)", "articles", "indefinite", "A1", "m", None, "Un libro", None),
    ("una", "a/an (fem)", "articles", "indefinite", "A1", "f", None, "Una casa", None),
    ("el", "the (masc)", "articles", "definite", "A1", "m", None, "El coche", None),
    ("la", "the (fem)", "articles", "definite", "A1", "f", None, "La mesa", None),
    ("los", "the (masc pl)", "articles", "definite", "A1", "m", None, "Los libros", None),
    ("las", "the (fem pl)", "articles", "definite", "A1", "f", None, "Las casas", None),
    # Question Words
    ("qué", "what", "questions", "question_words", "A1", None, None, "¿Qué haces?", None),
    ("quién", "who", "questions", "question_words", "A1", None, None, "¿Quién es?", None),
    ("dónde", "where", "questions", "question_words", "A1", None, None, "¿Dónde vives?", None),
    ("cómo", "how", "questions", "question_words", "A1", None, None, "¿Cómo estás?", None),
    ("cuál", "which", "questions", "question_words", "A1", None, None, "¿Cuál prefieres?", None),
    ("cuánto", "how much", "questions", "question_words", "A1", "m", None, "¿Cuánto cuesta?", None),
    ("cuánta", "how much (fem)", "questions", "question_words", "A1", "f", None, "¿Cuánta agua?", None),
    ("cuántos", "how many (masc pl)", "questions", "question_words", "A1", "m", None, "¿Cuántos libros?", None),
    ("cuántas", "how many (fem pl)", "questions", "question_words", "A1", "f", None, "¿Cuántas casas?", None),
    # Time expressions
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
    # Numbers
    ("uno", "one", "numbers", "counting", "A1", "m", None, "Uno, dos, tres", None),
    ("dos", "two", "numbers", "counting", "A1", None, None, "Dos libros", None),
    ("tres", "three", "numbers", "counting", "A1", None, None, "Tres casas", None),
]


def seed_spanish_vocab():
    """Seed Spanish vocabulary if table is empty."""
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) FROM spanish_vocab").fetchone()[0]
    if count == 0:
        for v in STARTER_VOCAB:
            conn.execute("""
                INSERT OR IGNORE INTO spanish_vocab (spanish, english, category, subcategory, level, gender, conjugation, example_sentence, audio_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, v)
        conn.commit()
        conn.close()
        logger.info("spanish_vocab_seeded", count=len(STARTER_VOCAB))
        return len(STARTER_VOCAB)
    conn.close()
    return 0


def generate_daily_practice(level: str, focus: str, duration_minutes: int) -> List[Dict]:
    """Generate daily practice exercises based on level and focus."""
    exercises = []

    if focus == "speaking_fluency":
        exercises.extend(_generate_speaking_exercises(level, duration_minutes))
    elif focus == "vocab_review":
        exercises.extend(_generate_vocab_exercises(level, duration_minutes))
    elif focus == "grammar":
        exercises.extend(_generate_grammar_exercises(level, duration_minutes))
    elif focus == "listening":
        exercises.extend(_generate_listening_exercises(level, duration_minutes))

    # Save to database for tracking
    _save_practice_plan(level, focus, exercises)

    return exercises


def _generate_speaking_exercises(level: str, duration: int) -> List[Dict]:
    """Generate speaking-focused exercises."""
    exercises = []

    # 1. Warm-up: Describe routine (2 min)
    exercises.append({
        "type": "speaking",
        "subtype": "describe_routine",
        "prompt": "Describe tu rutina diaria de mañana en 10 frases. Usa verbos reflexivos y conectores (primero, luego, después).",
        "target_structures": ["reflexive_verbs", "connectors", "present_tense"],
        "duration_minutes": 2,
        "level": level,
    })

    # 2. Photo description (3 min)
    exercises.append({
        "type": "speaking",
        "subtype": "photo_description",
        "prompt": "Describe una foto de tu ciudad/barrio. Qué hay, dónde está, qué hace la gente. Usa 'hay', 'estar', preposiciones de lugar.",
        "target_structures": ["hay", "estar_location", "prepositions"],
        "duration_minutes": 3,
        "level": level,
    })

    # 3. Role-play scenarios (5 min each)
    scenarios = [
        ("En el restaurante", "Pide comida, pregunta por ingredientes, pide la cuenta."),
        ("En la farmacia", "Explica un síntoma, pide recomendación, pregunta dosis."),
        ("En la entrevista", "Habla de tu experiencia, tus puntos fuertes, por qué quieres el trabajo."),
        ("Llamada telefónica", "Llama a una empresa para preguntar por un trabajo. Pregunta requisitos, horario, salario."),
    ]

    for title, prompt in scenarios[:2]:  # 2 scenarios = 10 min
        exercises.append({
            "type": "speaking",
            "subtype": "roleplay",
            "prompt": f"{title}: {prompt}",
            "target_structures": ["formal_register", "question_formation", "vocab_context"],
            "duration_minutes": 5,
            "level": level,
        })

    # 4. Opinion expression (5 min)
    exercises.append({
        "type": "speaking",
        "subtype": "opinion",
        "prompt": "¿Qué opinas del trabajo remoto vs presencial? Da 3 ventajas y 3 desventajas. Usa 'por un lado', 'por otro lado', 'en mi opinión'.",
        "target_structures": ["opinion_phrases", "connectors", "subjunctive_trigger" if level in ["B1", "B2"] else "indicative"],
        "duration_minutes": 5,
        "level": level,
    })

    # 5. Story narration (5 min)
    exercises.append({
        "type": "speaking",
        "subtype": "narration",
        "prompt": "Cuenta una anécdota divertida o interesante de tu vida. Usa pretérito e imperfecto. Detalla: cuándo, dónde, quién, qué pasó, cómo terminó.",
        "target_structures": ["preterite_imperfect", "time_markers", "connectors"],
        "duration_minutes": 5,
        "level": level,
    })

    return exercises


def _generate_vocab_exercises(level: str, duration: int) -> List[Dict]:
    """Generate vocabulary review exercises."""
    conn = get_db()

    # Get words due for review (spaced repetition)
    words = conn.execute("""
        SELECT * FROM spanish_vocab
        WHERE level = ?
        ORDER BY RANDOM()
        LIMIT 20
    """, (level,)).fetchall()

    conn.close()

    exercises = [{
        "type": "vocab",
        "subtype": "flashcards",
        "prompt": f"Repasa {len(words)} palabras del nivel {level}. Di la traducción y usa cada una en una frase.",
        "words": [dict(w) for w in words],
        "duration_minutes": duration,
        "level": level,
    }]

    return exercises


def _generate_grammar_exercises(level: str, duration: int) -> List[Dict]:
    """Generate grammar practice exercises."""
    grammar_topics = CEFR_CURRICULUM.get(level, {}).get("grammar", [])

    exercises = [{
        "type": "grammar",
        "subtype": "drill",
        "prompt": f"Practica: {', '.join(grammar_topics[:3])}. Completa ejercicios de conjugación y transformación.",
        "topics": grammar_topics[:3],
        "duration_minutes": duration,
        "level": level,
    }]

    return exercises


def _generate_listening_exercises(level: str, duration: int) -> List[Dict]:
    """Generate listening comprehension exercises."""
    exercises = [{
        "type": "listening",
        "subtype": "comprehension",
        "prompt": f"Escucha un audio de {duration} min (podcast, video, diálogo). Resume lo entendido. Anota 5 palabras nuevas.",
        "duration_minutes": duration,
        "level": level,
    }]

    return exercises


def _save_practice_plan(level: str, focus: str, exercises: List[Dict]):
    """Save practice plan to database."""
    conn = get_db()
    conn.execute("""
        INSERT INTO spanish_sessions (session_type, level, duration_seconds, exercises_completed, correct_count, total_count, notes)
        VALUES (?, ?, ?, 0, 0, ?, ?)
    """, (focus, level, sum(e.get("duration_minutes", 0) for e in exercises) * 60,
          len(exercises), json.dumps({"plan": exercises})))
    conn.commit()
    conn.close()


def update_streak() -> int:
    """Update daily streak counter."""
    conn = get_db()
    today = date.today().isoformat()

    # Check if already has entry for today
    existing = conn.execute("SELECT streak_days FROM spanish_progress WHERE date = ?", (today,)).fetchone()

    if existing:
        streak = existing["streak_days"]
    else:
        # Get last entry
        last = conn.execute("SELECT date, streak_days FROM spanish_progress ORDER BY date DESC LIMIT 1").fetchone()

        if last:
            last_date = date.fromisoformat(last["date"])
            yesterday = date.today() - __import__('datetime').timedelta(days=1)
            if last_date == yesterday:
                streak = last["streak_days"] + 1
            elif last_date == date.today():
                streak = last["streak_days"]
            else:
                streak = 1  # Streak broken
        else:
            streak = 1

        # Upsert today's progress
        conn.execute("""
            INSERT INTO spanish_progress (date, speaking_minutes, vocab_reviewed, new_words_learned, grammar_exercises, streak_days)
            VALUES (?, 0, 0, 0, 0, ?)
            ON CONFLICT(date) DO UPDATE SET streak_days = excluded.streak_days
        """, (today, streak))
        conn.commit()

    conn.close()
    return streak


def log_practice_session(session_type: str, level: str, duration_minutes: int,
                         exercises: int, correct: int, total: int, notes: str = ""):
    """Log a completed practice session."""
    conn = get_db()
    today = date.today().isoformat()

    # Ensure today's row exists
    update_streak()

    conn.execute("""
        INSERT INTO spanish_sessions (session_type, level, duration_seconds, exercises_completed, correct_count, total_count, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (session_type, level, duration_minutes * 60, exercises, correct, total, notes))

    # Update daily progress - match both naming conventions
    if session_type in ("speaking", "speaking_fluency"):
        conn.execute("""
            UPDATE spanish_progress SET speaking_minutes = speaking_minutes + ?
            WHERE date = ?
        """, (duration_minutes, today))
    elif session_type in ("vocab", "vocab_review"):
        conn.execute("""
            UPDATE spanish_progress SET vocab_reviewed = vocab_reviewed + ?
            WHERE date = ?
        """, (exercises, today))
    elif session_type == "grammar":
        conn.execute("""
            UPDATE spanish_progress SET grammar_exercises = grammar_exercises + ?
            WHERE date = ?
        """, (exercises, today))

    conn.commit()
    conn.close()


def get_vocab_for_review(level: str, limit: int = 20) -> List[Dict]:
    """Get vocabulary for spaced repetition review."""
    conn = get_db()
    words = conn.execute("""
        SELECT * FROM spanish_vocab
        WHERE level = ?
        ORDER BY RANDOM()
        LIMIT ?
    """, (level, limit)).fetchall()
    conn.close()
    return [dict(w) for w in words]


def get_progress_summary() -> Dict:
    """Get overall Spanish learning progress."""
    conn = get_db()

    # Overall stats
    stats = conn.execute("""
        SELECT
            COUNT(*) as active_days,
            SUM(speaking_minutes) as total_speaking,
            SUM(vocab_reviewed) as total_vocab,
            SUM(new_words_learned) as total_new,
            SUM(grammar_exercises) as total_grammar,
            MAX(streak_days) as max_streak
        FROM spanish_progress
    """).fetchone()

    # By level
    by_level = conn.execute("""
        SELECT level, COUNT(*) as sessions, SUM(duration_seconds)/60 as total_minutes
        FROM spanish_sessions
        GROUP BY level
    """).fetchall()

    # Recent sessions
    recent = conn.execute("""
        SELECT session_type, level, duration_seconds/60 as minutes, exercises_completed, started_at
        FROM spanish_sessions
        ORDER BY started_at DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return {
        "active_days": stats["active_days"] or 0,
        "total_speaking_minutes": stats["total_speaking"] or 0,
        "total_vocab_reviewed": stats["total_vocab"] or 0,
        "total_new_words": stats["total_new"] or 0,
        "total_grammar_exercises": stats["total_grammar"] or 0,
        "max_streak": stats["max_streak"] or 0,
        "by_level": [dict(l) for l in by_level],
        "recent_sessions": [dict(s) for s in recent],
    }