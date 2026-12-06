"""
Utility Modules - Resume parsing, LLM client, config loading.
"""
import json
import structlog
from pathlib import Path
from typing import Dict, Any, List, Optional

import pdfminer.high_level
import pdfminer.layout

logger = structlog.get_logger()


def parse_resume(path: str) -> str:
    """Extract text from PDF resume."""
    try:
        text = pdfminer.high_level.extract_text(path)
        return text.strip()
    except Exception as e:
        logger.error("resume_parse_failed", path=path, error=str(e))
        return ""


def extract_skills(resume_text: str) -> List[str]:
    """Extract skills from resume text using keyword matching."""
    # Common tech/operations skills to look for
    skill_keywords = [
        # Languages
        "python", "javascript", "typescript", "java", "go", "rust", "c++", "c#", "ruby", "php", "swift", "kotlin", "sql",
        # Frameworks
        "django", "flask", "fastapi", "react", "vue", "angular", "nextjs", "nuxt", "spring", "express", "nestjs",
        # Databases
        "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "sqlite", "dynamodb",
        # Cloud/DevOps
        "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ansible", "ci/cd", "github actions", "gitlab",
        # Tools
        "git", "linux", "bash", "vim", "vscode", "jira", "confluence",
        # Concepts
        "microservices", "rest", "graphql", "grpc", "message queues", "rabbitmq", "kafka",
        "testing", "tdd", "unit testing", "integration testing",
        "agile", "scrum", "kanban",
        # Operations/Supply Chain
        "supply chain", "logistics", "procurement", "vendor management", "vendor mgmt",
        "p&l", "budget", "forecasting", "erp", "sap", "oracle", "tableau", "power bi",
        "process improvement", "lean", "six sigma", "kaizen", "root cause analysis",
        "project management", "program management", "stakeholder management",
        "cross-functional", "team leadership", "vendor governance", "sourcing",
        "inventory management", "warehouse", "distribution", "last mile",
        "fleet management", "driver acquisition", "retention", "onboarding",
        "marketplace operations", "supply side", "demand side",
    ]

    text_lower = resume_text.lower()
    found = [skill for skill in skill_keywords if skill in text_lower]

    return list(set(found))


def load_config() -> Dict[str, Any]:
    """Load and merge config.yaml with resume data."""
    import yaml

    config_path = Path("config.yaml")
    with open(config_path) as f:
        config = yaml.safe_load(f)

    # Parse resume and extract skills
    resume_path = config["resume"]["path"]
    resume_text = parse_resume(resume_path)
    skills = extract_skills(resume_text)

    config["resume"]["text"] = resume_text
    config["resume"]["skills"] = skills
    config["resume_skills"] = skills

    return config


class LLMClient:
    """Local LLM client supporting Ollama and llama.cpp. Gracefully handles missing LLM."""

    def __init__(self):
        import yaml
        with open("config.yaml") as f:
            config = yaml.safe_load(f)

        self.provider = config["llm"].get("provider", "none")
        self.model = config["llm"].get("model", "")
        self.base_url = config["llm"].get("base_url", "http://localhost:11434")
        self.enabled = False

        if self.provider == "ollama":
            try:
                self._init_ollama()
                self.enabled = True
            except Exception as e:
                logger.warning("ollama_init_failed", error=str(e))
        elif self.provider == "llama.cpp":
            try:
                self._init_llama_cpp()
                self.enabled = True
            except Exception as e:
                logger.warning("llama_cpp_init_failed", error=str(e))
        else:
            logger.info("llm_disabled", provider=self.provider)

    def _init_ollama(self):
        import httpx
        self.client = httpx.Client(timeout=120.0, base_url=self.base_url)
        # Test connection
        self.client.get("/api/tags").raise_for_status()

    def _init_llama_cpp(self):
        from llama_cpp import Llama
        model_path = Path("config.yaml").parent / "models" / self.model
        self.llm = Llama(model_path=str(model_path), n_ctx=4096, n_threads=4)

    def generate(self, prompt: str, json_mode: bool = False, max_tokens: int = 2000) -> str:
        """Generate completion from local LLM. Returns empty JSON if disabled."""
        if not self.enabled:
            if json_mode:
                return '{"score": 50, "reasoning": "LLM not configured"}'
            return ""

        if self.provider == "ollama":
            return self._generate_ollama(prompt, json_mode, max_tokens)
        else:
            return self._generate_llama_cpp(prompt, json_mode, max_tokens)

    def _generate_ollama(self, prompt: str, json_mode: bool, max_tokens: int) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": max_tokens, "temperature": 0.3}
        }
        if json_mode:
            payload["format"] = "json"

        resp = self.client.post("/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json()["response"]

    def _generate_llama_cpp(self, prompt: str, json_mode: bool, max_tokens: int) -> str:
        if json_mode:
            prompt += "\n\nReturn ONLY valid JSON. No markdown, no explanation."

        output = self.llm(prompt, max_tokens=max_tokens, temperature=0.3, stop=["```"])
        return output["choices"][0]["text"].strip()


# Backward compatibility
def load_config_legacy():
    return load_config()