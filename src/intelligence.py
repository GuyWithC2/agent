"""
Intelligence Module - Job scoring, resume tailoring, semantic matching.
Uses local LLM (Ollama/llama.cpp) for final assessment.
"""
import json
import re
import structlog
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from src.models import get_db
from src.utils import parse_resume, extract_skills
from src.utils import LLMClient
from src.config import load_config

logger = structlog.get_logger()


def redact_pii(text: str) -> str:
    """Strip email addresses and phone numbers from text before sending to LLM."""
    # Email regex
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL REDACTED]', text)
    # Phone regex (various formats)
    text = re.sub(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', '[PHONE REDACTED]', text)
    return text


class JobScorer:
    """Multi-stage job scoring: rules -> vector similarity -> LLM."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.min_score = config.get("filters", {}).get("min_score", 70)
        # Read from nested resume config
        resume_cfg = config.get("resume", {})
        self.resume_skills = resume_cfg.get("skills", [])
        self.preferred_roles = resume_cfg.get("preferred_roles", [])
        self.exclude_keywords = config.get("filters", {}).get("exclude_keywords", [])
        self.require_keywords = config.get("filters", {}).get("require_keywords", [])
        self.llm = LLMClient()

    def score_job(self, job: Dict) -> Dict[str, Any]:
        """Score a single job through all stages."""
        # Stage 1: Rule-based filter (fast, deterministic)
        rule_score, rule_details = self._rule_score(job)

        if rule_score < 30:  # Hard filter
            return self._build_result(job, rule_score, 0, 0, "NO_GO", rule_details, [], [])

        # Stage 2: Vector similarity (semantic match)
        vector_score, matched, missing = self._vector_score(job)

# Stage 3: LLM assessment (only for promising candidates)
        # Weight rule_score heavily (0.7) since vector similarity is unreliable without embeddings
        combined_pre_llm = int(rule_score * 0.7 + vector_score * 100 * 0.3)
        
        # When LLM is disabled, use rule_score as primary (vector is unreliable without embeddings)
        if not self.llm.enabled:
            final_score = rule_score
            llm_score = rule_score
            llm_reasoning = "LLM disabled - using rule-based score"
        elif combined_pre_llm >= 50:
            llm_score, llm_reasoning = self._llm_score(job, matched, missing)
            final_score = int(rule_score * 0.5 + vector_score * 100 * 0.2 + llm_score * 0.3)
        else:
            llm_score = combined_pre_llm
            llm_reasoning = "Below threshold for LLM review"
            final_score = combined_pre_llm

        verdict = "GO" if final_score >= self.min_score else "NO_GO"

        # Attach final_score to job dict for _build_result to pick up
        job["final_score"] = final_score

        return self._build_result(job, rule_score, vector_score, llm_score, verdict,
                                 llm_reasoning, matched, missing)

    def _rule_score(self, job: Dict) -> tuple:
        """Deterministic rule-based scoring (0-100)."""
        score = 50  # Base
        details = []

        # Title match
        title_lower = job.get("title", "").lower()
        for role in self.preferred_roles:
            if role.lower() in title_lower:
                score += 15
                details.append(f"Title matches preferred role: {role}")

        # Exclude keywords (Senior, Lead, etc.)
        for kw in self.exclude_keywords:
            if kw.lower() in title_lower:
                score -= 30
                details.append(f"Excluded keyword in title: {kw}")

        # Require keywords
        for kw in self.require_keywords:
            if kw.lower() not in title_lower and kw.lower() not in job.get("description", "").lower():
                score -= 20
                details.append(f"Missing required keyword: {kw}")

        # Location match
        location = job.get("location", "").lower()
        preferred_loc = self.config.get("location", {}).get("city", "").lower()
        if preferred_loc and preferred_loc in location:
            score += 10
            details.append(f"Location match: {preferred_loc}")

        # Workplace preference
        workplace = job.get("workplace_type", "")
        if workplace == "remote":
            score += 5
        elif workplace == "hybrid":
            score += 3

        # Salary check
        salary_min = job.get("salary_min", 0)
        min_salary = self.config.get("resume", {}).get("min_salary_eur", 0)
        if salary_min and min_salary and salary_min >= min_salary:
            score += 10
            details.append(f"Salary meets minimum: {salary_min} >= {min_salary}")

        return max(0, min(100, score)), details

    def _vector_score(self, job: Dict) -> tuple:
        """Semantic similarity using embeddings (0-1)."""
        # For now, simple keyword overlap - replace with sentence-transformers
        job_text = f"{job.get('title', '')} {job.get('description', '')}".lower()
        resume_skills = [s.lower() for s in self.resume_skills]

        matched = []
        missing = []

        for skill in resume_skills:
            if skill in job_text:
                matched.append(skill)
            else:
                missing.append(skill)

        if not resume_skills:
            return 0.5, [], []

        overlap = len(matched) / len(resume_skills)
        return overlap, matched, missing

    def _llm_score(self, job: Dict, matched: List, missing: List) -> tuple:
        """LLM assessment of fit (0-100)."""
        prompt = f"""Rate this job match for the candidate (0-100).

JOB:
Title: {job.get('title')}
Company: {job.get('company', 'Unknown')}
Location: {job.get('location')}
Workplace: {job.get('workplace_type')}
Description: {redact_pii(job.get('description', '')[:2000])}

CANDIDATE:
Skills: {', '.join(self.resume_skills[:20])}
Preferred Roles: {', '.join(self.preferred_roles)}
Experience: {self.config.get('resume', {}).get('experience_years', 'N/A')} years
Visa: {self.config.get('resume', {}).get('visa_status', 'N/A')}

MATCHED SKILLS: {', '.join(matched[:10])}
MISSING SKILLS: {', '.join(missing[:10])}

Return JSON only: {{"score": 0-100, "reasoning": "brief explanation"}}"""

        try:
            response = self.llm.generate(prompt, json_mode=True)
            data = json.loads(response)
            return data.get("score", 50), data.get("reasoning", "")
        except Exception as e:
            logger.warning("llm_score_failed", error=str(e))
            return 50, "LLM unavailable"

    def _build_result(self, job: Dict, rule: int, vector: float, llm: int,
                     verdict: str, reasoning: str, matched: List, missing: List) -> Dict:
        return {
            "job_id": job.get("id"),
            "score": job.get("final_score", 0),  # Use final_score as the main score
            "rule_score": rule,
            "vector_score": vector,
            "llm_score": llm,
            "verdict": verdict,
            "reasoning": reasoning,
            "matched_skills": matched,
            "missing_skills": missing,
            "tailored_resume": None,
            "cover_letter": None
        }


def score_jobs(region: str = "ES", workflow_type: str = "mobility", limit: int = 50) -> int:
    """Score all unscored jobs for a region/workflow."""
    from src.config import load_config

    config = load_config()
    scorer = JobScorer(config)

    conn = get_db()

    # Get unscored jobs
    jobs = conn.execute("""
        SELECT j.*, c.name AS company_name
        FROM jobs j
        JOIN companies c ON j.company_id = c.id
        LEFT JOIN job_scores js ON j.id = js.job_id
        WHERE js.job_id IS NULL
          AND j.region = ?
        ORDER BY j.fetched_at DESC
        LIMIT ?
    """, (region, limit)).fetchall()

    scored_count = 0
    for job in jobs:
        job_dict = dict(job)
        job_dict["company"] = job_dict.pop("company_name")
        job_dict["id"] = job_dict["id"]

        result = scorer.score_job(job_dict)

        # Save score
        matched_skills_json = json.dumps(result["matched_skills"])
        missing_skills_json = json.dumps(result["missing_skills"])
        reasoning_str = str(result["reasoning"])
        
        conn.execute("""
            INSERT INTO job_scores (job_id, score, rule_score, vector_score, llm_score,
                                   verdict, reasoning, matched_skills, missing_skills)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            result["job_id"],
            result["score"],
            result["rule_score"],
            result["vector_score"],
            result["llm_score"],
            result["verdict"],
            reasoning_str,
            json.dumps(result["matched_skills"]),
            json.dumps(result["missing_skills"])
        ))
        scored_count += 1

        # Log event
        conn.execute("""
            INSERT INTO events (workflow, event_type, entity_type, entity_id, message, details)
            VALUES (?, 'score_complete', 'job', ?, ?, ?)
        """, (workflow_type, result["job_id"],
             f"Scored {result['verdict']}: {job_dict['title']}",
             json.dumps({"score": result["score"], "verdict": result["verdict"]})))

    conn.commit()
    conn.close()

    logger.info("batch_scoring_complete", region=region, workflow=workflow_type, scored=scored_count)
    return scored_count


def tailor_resume(job_id: int) -> Dict[str, str]:
    """Generate tailored resume and cover letter for a specific job."""
    from src.config import load_config
    from src.utils import LLMClient
    from src.utils import parse_resume

    config = load_config()
    llm = LLMClient()

    conn = get_db()
    job = conn.execute("""
        SELECT j.*, c.name AS company, js.matched_skills, js.missing_skills
        FROM jobs j
        JOIN companies c ON j.company_id = c.id
        JOIN job_scores js ON j.id = js.job_id
        WHERE j.id = ?
    """, (job_id,)).fetchone()
    conn.close()

    if not job:
        return {}

    resume_path = config["resume"]["path"]
    resume_text = parse_resume(resume_path)
    resume_text = redact_pii(resume_text)  # Strip PII before sending to LLM

    matched = json.loads(job["matched_skills"]) if job["matched_skills"] else []
    missing = json.loads(job["missing_skills"]) if job["missing_skills"] else []

    prompt = f"""Tailor this resume for the specific job.

ORIGINAL RESUME:
{resume_text[:3000]}

JOB:
Title: {job['title']}
Company: {job['company']}
Description: {job['description'][:2000]}
Matched Skills: {', '.join(matched)}
Missing Skills: {', '.join(missing)}

Generate:
1. TAILORED RESUME - Emphasize matched skills, add relevant keywords from job description
2. COVER LETTER - Professional, specific to this company and role

Return JSON: {{"tailored_resume": "...", "cover_letter": "..."}}"""

    try:
        response = llm.generate(prompt, json_mode=True)
        data = json.loads(response)

        # Save to database
        conn = get_db()
        conn.execute("""
            UPDATE job_scores
            SET tailored_resume = ?, cover_letter = ?
            WHERE job_id = ?
        """, (data.get("tailored_resume", ""), data.get("cover_letter", ""), job_id))
        conn.commit()
        conn.close()

        return data
    except Exception as e:
        logger.error("tailor_failed", job_id=job_id, error=str(e))
        return {}