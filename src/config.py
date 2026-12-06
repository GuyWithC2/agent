"""
Config Module - Load configuration from YAML.
"""
import yaml
from pathlib import Path
from typing import Dict, Any

_config_cache = None


def load_config() -> Dict[str, Any]:
    """Load config.yaml with caching."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    config_path = Path("config.yaml")
    with open(config_path) as f:
        _config_cache = yaml.safe_load(f)

    # Promote resume fields to top level for JobScorer compatibility
    resume = _config_cache.get("resume", {})
    if resume:
        _config_cache["preferred_roles"] = resume.get("preferred_roles", [])
        _config_cache["experience_years"] = resume.get("experience_years", 0)
        _config_cache["visa_status"] = resume.get("visa_status", "")
        _config_cache["min_salary_eur"] = resume.get("min_salary_eur", 0)
        _config_cache["languages"] = resume.get("languages", [])

    # Parse resume if path exists
    resume_path = resume.get("path", "")
    if resume_path:
        from src.utils import parse_resume, extract_skills
        resume_text = parse_resume(resume_path)
        skills = extract_skills(resume_text)
        resume["text"] = resume_text
        resume["skills"] = skills
        _config_cache["resume_skills"] = skills

    return _config_cache


def get_config(key: str = None):
    """Get config value by key (dot notation supported)."""
    config = load_config()
    if key is None:
        return config

    keys = key.split(".")
    value = config
    for k in keys:
        if isinstance(value, dict):
            value = value.get(k)
        else:
            return None
        if value is None:
            return None
    return value


def reload_config():
    """Force reload config from disk."""
    global _config_cache
    _config_cache = None
    return load_config()