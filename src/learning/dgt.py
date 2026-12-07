"""
DGT Learning Module - Question bank, quiz generation, exam simulation.
"""
import json
import random
import structlog
from datetime import date
from typing import List, Dict, Any

from src.models import get_db

logger = structlog.get_logger()


# DGT Official Categories (matching real exam structure)
DGT_CATEGORIES = {
    "motorcycle": {
        "road_signs": {
            "warning_signs": "Señales de peligro (triángulo rojo)",
            "regulatory_signs": "Señales de obligación/prohibición (círculo rojo/azul)",
            "information_signs": "Señales de información (rectangular azul/verde)",
        },
        "crossways_roundabouts": {
            "roundabouts": "Glorietas - prioridad, carriles, salida",
            "crossways": "Cruces - preferencia, semáforos, stop/ceda",
        },
        "right_of_way": {
            "priority": "Prioridad de paso - general, rotondas, carriles",
        },
        "size_weight_speed": {
            "speed_limits": "Límites de velocidad - vía urbana, interurbana, autopista",
            "dimensions": "Dimensiones y pesos máximos autorizados",
        },
        "safety_signs": {
            "helmet_lights": "Casco homologado, luces obligatorias, equipamiento",
        },
    },
    "car": {
        "road_signs": {
            "warning_signs": "Señales de peligro",
            "regulatory_signs": "Señales de obligación y prohibición",
            "information_signs": "Señales de información y servicio",
        },
        "crossways_roundabouts": {
            "roundabouts": "Glorietas - normas de circulación",
            "crossways": "Cruces y preferencias",
        },
        "right_of_way": {
            "priority": "Prioridad de paso",
        },
        "size_weight_speed": {
            "speed_limits": "Límites de velocidad",
            "dimensions": "Masa máxima autorizada, dimensiones",
        },
        "safety_signs": {
            "seatbelt_alcohol": "Cinturón de seguridad, alcohol, drogas, distracciones",
        },
    }
}

# Real DGT Questions (sample of official-style questions)
DGT_QUESTIONS = {
    "motorcycle": [
        {
            "category": "road_signs",
            "subcategory": "warning_signs",
            "question": "¿Qué indica una señal triangular con fondo blanco y borde rojo?",
            "options": ["Peligro", "Obligación", "Prohibición", "Información"],
            "correct": 0,
            "explanation": "Las señales triangulares con fondo blanco y borde rojo indican peligro.",
            "difficulty": 1
        },
        {
            "category": "road_signs",
            "subcategory": "regulatory_signs",
            "question": "Una señal circular con fondo azul y símbolo blanco indica:",
            "options": ["Prohibición", "Obligación", "Peligro", "Información"],
            "correct": 1,
            "explanation": "Las señales circulares azules indican obligación.",
            "difficulty": 1
        },
        {
            "category": "crossways_roundabouts",
            "subcategory": "roundabouts",
            "question": "En una glorieta, ¿quién tiene preferencia?",
            "options": ["El que entra", "El que ya circula", "El más rápido", "El más grande"],
            "correct": 1,
            "explanation": "En las glorietas tiene preferencia quien ya circula por ella.",
            "difficulty": 1
        },
        {
            "category": "crossways_roundabouts",
            "subcategory": "crossways",
            "question": "En un cruce sin señalización, ¿quién tiene preferencia?",
            "options": ["El que viene por la derecha", "El que viene por la izquierda", "El más rápido", "El que pita primero"],
            "correct": 0,
            "explanation": "En cruces sin señalización, tiene preferencia quien viene por la derecha.",
            "difficulty": 2
        },
        {
            "category": "right_of_way",
            "subcategory": "priority",
            "question": "¿Qué vehículo tiene preferencia en una rotonda?",
            "options": ["El que entra", "El que sale", "El que ya circula", "El más rápido"],
            "correct": 2,
            "explanation": "En rotondas, tiene preferencia quien ya circula por ella.",
            "difficulty": 1
        },
        {
            "category": "size_weight_speed",
            "subcategory": "speed_limits",
            "question": "Límite de velocidad genérico para motocicletas en vía urbana:",
            "options": ["30 km/h", "50 km/h", "70 km/h", "90 km/h"],
            "correct": 1,
            "explanation": "El límite genérico en vía urbana es 50 km/h salvo señalización distinta.",
            "difficulty": 2
        },
        {
            "category": "size_weight_speed",
            "subcategory": "dimensions",
            "question": "Longitud máxima de una motocicleta con sidecar:",
            "options": ["2,5 m", "3,0 m", "3,5 m", "4,0 m"],
            "correct": 1,
            "explanation": "La longitud máxima permitida es 3,0 metros.",
            "difficulty": 3
        },
        {
            "category": "safety_signs",
            "subcategory": "helmet_lights",
            "question": "El casco de motocicleta debe ser:",
            "options": ["Homologado", "De color brillante", "De cuero", "Opcional en ciudad"],
            "correct": 0,
            "explanation": "El casco debe estar homologado según normativa vigente.",
            "difficulty": 1
        },
    ],
    "car": [
        {
            "category": "road_signs",
            "subcategory": "warning_signs",
            "question": "Una señal triangular con fondo blanco y borde rojo advierte de:",
            "options": ["Peligro", "Obligación", "Prohibición", "Información"],
            "correct": 0,
            "explanation": "Las señales triangulares rojas advierten de peligro.",
            "difficulty": 1
        },
        {
            "category": "road_signs",
            "subcategory": "regulatory_signs",
            "question": "Señal circular roja con fondo blanco y una línea horizontal negra significa:",
            "options": ["Prohibido adelantar", "Prohibido girar", "Prohibido el paso", "Velocidad máxima"],
            "correct": 2,
            "explanation": "Señal de prohibición de paso a todo vehículo.",
            "difficulty": 2
        },
        {
            "category": "crossways_roundabouts",
            "subcategory": "roundabouts",
            "question": "En glorieta, el carril derecho se usa para:",
            "options": ["Salir en la primera salida", "Circular a alta velocidad", "Adelantar", "Parar"],
            "correct": 0,
            "explanation": "El carril derecho es para tomar la primera salida.",
            "difficulty": 2
        },
        {
            "category": "size_weight_speed",
            "subcategory": "speed_limits",
            "question": "Límite de velocidad en autopista para turismos:",
            "options": ["100 km/h", "120 km/h", "130 km/h", "140 km/h"],
            "correct": 1,
            "explanation": "Límite genérico en autopista es 120 km/h.",
            "difficulty": 1
        },
        {
            "category": "safety_signs",
            "subcategory": "seatbelt_alcohol",
            "question": "Tasa máxima de alcohol en sangre para conductores noveles:",
            "options": ["0,15 g/l", "0,25 g/l", "0,30 g/l", "0,50 g/l"],
            "correct": 0,
            "explanation": "Para conductores noveles y profesionales, el límite es 0,15 g/l.",
            "difficulty": 2
        },
    ]
}


def fetch_dgt_questions(license_type: str) -> int:
    """
    Fetch/update DGT questions from official source.
    Note: Real implementation would scrape DGT website or use official API.
    For now, seeds realistic official-style questions.
    """
    conn = get_db()

    questions = DGT_QUESTIONS.get(license_type, [])
    count = 0

    for q in questions:
        # Check if question already exists
        existing = conn.execute("""
            SELECT id FROM dgt_questions
            WHERE license_type = ? AND category = ? AND subcategory = ? AND question_text = ?
        """, (license_type, q["category"], q["subcategory"], q["question"])).fetchone()

        if not existing:
            conn.execute("""
                INSERT INTO dgt_questions (license_type, category, subcategory, question_text, options, correct_answer, explanation, difficulty, is_official)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (license_type, q["category"], q["subcategory"], q["question"],
                  json.dumps(q["options"]), q["correct"], q["explanation"], q["difficulty"], 1))
            count += 1

    conn.commit()
    conn.close()
    logger.info("dgt_questions_seeded", license_type=license_type, count=count)
    return count


def generate_daily_quiz(license_type: str, topics: List[str] = None, num_questions: int = 20) -> List[Dict]:
    """Generate a daily quiz for practice."""
    conn = get_db()

    # Get available questions (excluding headers)
    query = """
        SELECT * FROM dgt_questions
        WHERE license_type = ? AND question_text != 'CATEGORY_HEADER'
    """
    params = [license_type]

    if topics:
        placeholders = ",".join("?" * len(topics))
        query += f" AND category IN ({placeholders})"
        params.extend(topics)

    questions = conn.execute(query, params).fetchall()
    conn.close()

    if not questions:
        return []

    # Select random questions
    selected = random.sample(questions, min(num_questions, len(questions)))

    quiz = []
    for q in selected:
        options = json.loads(q["options"]) if q["options"] else []
        quiz.append({
            "id": q["id"],
            "category": q["category"],
            "subcategory": q["subcategory"],
            "question": q["question_text"],
            "options": options,
            "correct": q["correct_answer"],
            "explanation": q["explanation"],
            "difficulty": q["difficulty"]
        })

    return quiz


def start_exam_simulation(license_type: str, num_questions: int = 30) -> Dict:
    """Start a full exam simulation (matches real DGT test format)."""
    # Real DGT test: 30 questions, 30 minutes, max 3 errors to pass
    quiz = generate_daily_quiz(license_type, num_questions=num_questions)

    return {
        "license_type": license_type,
        "mode": "exam_simulation",
        "total_questions": len(quiz),
        "time_limit_minutes": 30,
        "max_errors": 3,
        "questions": quiz,
        "started_at": date.today().isoformat()
    }


def save_quiz_session(license_type: str, mode: str, answers: List[Dict]) -> Dict:
    """Save quiz/exam session results."""
    conn = get_db()

    total = len(answers)
    correct = sum(1 for a in answers if a.get("is_correct"))
    score = (correct / total * 100) if total > 0 else 0

    # Create session
    cursor = conn.execute("""
        INSERT INTO dgt_sessions (license_type, mode, total_questions, correct_answers, score, duration_seconds)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (license_type, mode, total, correct, score, 0))
    session_id = cursor.lastrowid

    # Save individual answers
    for ans in answers:
        conn.execute("""
            INSERT INTO dgt_answers (session_id, question_id, user_answer, is_correct, time_seconds)
            VALUES (?, ?, ?, ?, ?)
        """, (session_id, ans["question_id"], ans["user_answer"], ans["is_correct"], ans.get("time_seconds", 0)))

    conn.commit()
    conn.close()

    return {
        "session_id": session_id,
        "score": score,
        "correct": correct,
        "total": total,
        "passed": score >= 90  # DGT requires 90% (max 3 errors on 30)
    }


def get_mistakes_for_review(license_type: str, limit: int = 20) -> List[Dict]:
    """Get questions the user got wrong recently for review."""
    conn = get_db()

    mistakes = conn.execute("""
        SELECT DISTINCT q.*, da.user_answer
        FROM dgt_questions q
        JOIN dgt_answers da ON q.id = da.question_id
        JOIN dgt_sessions ds ON da.session_id = ds.id
        WHERE q.license_type = ?
          AND da.is_correct = 0
          AND q.question_text != 'CATEGORY_HEADER'
        ORDER BY ds.started_at DESC
        LIMIT ?
    """, (license_type, limit)).fetchall()

    conn.close()
    return [dict(m) for m in mistakes]


def get_progress_stats(license_type: str) -> Dict:
    """Get learning progress statistics."""
    conn = get_db()

    stats = conn.execute("""
        SELECT
            COUNT(*) as total_sessions,
            AVG(score) as avg_score,
            MAX(score) as best_score,
            SUM(total_questions) as total_questions,
            SUM(correct_answers) as total_correct,
            COUNT(DISTINCT date(started_at)) as active_days
        FROM dgt_sessions
        WHERE license_type = ?
    """, (license_type,)).fetchone()

    # By category
    by_cat = conn.execute("""
        SELECT q.category, q.subcategory,
               COUNT(da.id) as attempts,
               SUM(CASE WHEN da.is_correct = 1 THEN 1 ELSE 0 END) as correct
        FROM dgt_questions q
        JOIN dgt_answers da ON q.id = da.question_id
        JOIN dgt_sessions ds ON da.session_id = ds.id
        WHERE q.license_type = ? AND q.question_text != 'CATEGORY_HEADER'
        GROUP BY q.category, q.subcategory
    """, (license_type,)).fetchall()

    conn.close()

    return {
        "license_type": license_type,
        "total_sessions": stats["total_sessions"] or 0,
        "avg_score": round(stats["avg_score"] or 0, 1),
        "best_score": stats["best_score"] or 0,
        "total_questions_answered": stats["total_questions"] or 0,
        "total_correct": stats["total_correct"] or 0,
        "accuracy": round((stats["total_correct"] or 0) / max(1, stats["total_questions"] or 1) * 100, 1),
        "active_days": stats["active_days"] or 0,
        "by_category": [dict(c) for c in by_cat]
    }