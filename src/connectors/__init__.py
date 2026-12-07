"""
Base Connector Classes - Abstract base for all job source connectors.
Each connector handles fetching, parsing, and normalizing jobs from a specific source.
"""
import httpx
import json
import time
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from selectolax.parser import HTMLParser
import structlog

from src.models import get_db, DB_PATH

logger = structlog.get_logger()


class BaseConnector(ABC):
    """Abstract base class for job connectors."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        self.company_name = company_name
        self.config = config
        self.selectors = config.get("selector_config", {})
        self.base_url = config.get("career_url", "")
        self.client = httpx.Client(
            timeout=30.0,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
            follow_redirects=True
        )

    @abstractmethod
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch and parse jobs from the source. Return list of normalized job dicts."""
        pass

    def fetch_html(self, url: str) -> Optional[HTMLParser]:
        """Fetch HTML page and return parsed tree."""
        try:
            resp = self.client.get(url)
            resp.raise_for_status()
            return HTMLParser(resp.text)
        except Exception as e:
            logger.error("fetch_failed", url=url, error=str(e))
            return None

    def fetch_json(self, url: str, params: Dict = None) -> Optional[Dict]:
        """Fetch JSON endpoint."""
        try:
            resp = self.client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("json_fetch_failed", url=url, error=str(e))
            return None

    def parse_job_card(self, node, selectors: Dict) -> Optional[Dict]:
        """Parse a single job card element using CSS selectors."""
        try:
            title_sel = selectors.get("title", "h3")
            link_sel = selectors.get("link", "a@href")
            location_sel = selectors.get("location", ".location")

            title_el = node.css_first(title_sel)
            link_el = node.css_first(link_sel)
            location_el = node.css_first(location_sel)

            if not title_el or not link_el:
                return None

            title = title_el.text(strip=True)
            url = link_el.attributes.get("href", "")
            if url and not url.startswith("http"):
                from urllib.parse import urljoin
                url = urljoin(self.base_url, url)

            location = location_el.text(strip=True) if location_el else ""

            return {
                "title": title,
                "url": url,
                "location": location,
                "raw_html": node.html
            }
        except Exception as e:
            logger.warning("parse_card_failed", error=str(e))
            return None

    def save_jobs(self, jobs: List[Dict]) -> int:
        """Save fetched jobs to database. Returns count of new jobs."""
        conn = get_db()
        new_count = 0

        # Get company ID
        company_row = conn.execute("SELECT id FROM companies WHERE name = ?", (self.company_name,)).fetchone()
        if not company_row:
            logger.warning("company_not_found", company=self.company_name)
            return 0
        company_id = company_row["id"]

        for job in jobs:
            try:
                # Check if already exists
                existing = conn.execute(
                    "SELECT id FROM jobs WHERE company_id = ? AND url = ?",
                    (company_id, job["url"])
                ).fetchone()

                if existing:
                    continue

                conn.execute("""
                    INSERT INTO jobs (company_id, external_id, title, description, url, location, region, raw_data, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    company_id,
                    job.get("external_id", job["url"]),
                    job["title"],
                    job.get("description", ""),
                    job["url"],
                    job.get("location", ""),
                    job.get("region", "ES"),
                    json.dumps(job.get("raw_data", {})),
                    datetime.now().isoformat()
                ))
                new_count += 1
            except Exception as e:
                logger.error("save_job_failed", job=job.get("title"), error=str(e))

        conn.commit()
        conn.close()
        return new_count

    def run(self) -> int:
        """Execute full fetch -> parse -> save cycle. Returns new job count."""
        start = time.time()
        logger.info("connector_start", company=self.company_name)

        try:
            jobs = self.fetch_jobs()
            new_count = self.save_jobs(jobs)
            duration = time.time() - start

            # Update connector health
            conn = get_db()
            conn.execute("""
                INSERT INTO connector_health (connector_name, last_success, total_fetches, successful_fetches, avg_response_time_ms, updated_at)
                VALUES (?, ?, 1, 1, ?, ?)
                ON CONFLICT(connector_name) DO UPDATE SET
                    last_success = excluded.last_success,
                    total_fetches = total_fetches + 1,
                    successful_fetches = successful_fetches + 1,
                    avg_response_time_ms = (avg_response_time_ms * (total_fetches - 1) + excluded.avg_response_time_ms) / total_fetches,
                    updated_at = excluded.updated_at
            """, (self.company_name, datetime.now().isoformat(), duration * 1000, datetime.now().isoformat()))
            conn.commit()
            conn.close()

            logger.info("connector_complete", company=self.company_name, fetched=len(jobs), new=new_count, duration_ms=duration*1000)
            return new_count

        except Exception as e:
            duration = time.time() - start
            # Update health with failure
            conn = get_db()
            conn.execute("""
                INSERT INTO connector_health (connector_name, last_failure, total_fetches, consecutive_failures, last_error, updated_at)
                VALUES (?, ?, 1, 1, ?, ?)
                ON CONFLICT(connector_name) DO UPDATE SET
                    last_failure = excluded.last_failure,
                    total_fetches = total_fetches + 1,
                    consecutive_failures = consecutive_failures + 1,
                    last_error = excluded.last_error,
                    updated_at = excluded.updated_at
            """, (self.company_name, datetime.now().isoformat(), str(e), datetime.now().isoformat()))
            conn.commit()
            conn.close()

            logger.error("connector_failed", company=self.company_name, error=str(e), duration_ms=duration*1000)
            raise


    def _is_spain_location(self, location: str) -> bool:
        """Check if location is in Spain."""
        spain_keywords = ["spain", "españa", "madrid", "barcelona", "valencia", "sevilla",
                          "zaragoza", "malaga", "murcia", "palma", "las palmas", "bilbao",
                          "alicante", "cordoba", "valladolid", "vigo", "gijon", "hospitalet",
                          "vitoria", "la coruna", "granada", "elche", "oviedo", "badalona",
                          "cartagena", "terrassa", "jaen", "sabadell", "mostoles", "alcala",
                          "fuenlabrada", "leganes", "gijon", "pamplona", "almeria", "santander",
                          "castellon", "burgos", "albacete", "salamanca", "logrono", "huelva",
                          "marbella", "lerida", "tarragona", "mataro", "dos hermanas", "torrevieja"]
        location_lower = location.lower()
        return any(kw in location_lower for kw in spain_keywords)

    def _detect_workplace(self, job: Dict) -> str:
        """Detect workplace type from job data."""
        content = job.get("description", "").lower() or job.get("content", "").lower() or job.get("descriptionPlain", "").lower() or job.get("jobDescription", "").lower()
        if any(kw in content for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class RSSConnector(BaseConnector):
    """Connector for RSS/Atom feeds."""

    def __init__(self, company_name: str, config: Dict, feed_url: str):
        super().__init__(company_name, config)
        self.feed_url = feed_url

    def fetch_jobs(self) -> List[Dict]:
        import feedparser
        feed = feedparser.parse(self.feed_url)
        jobs = []
        for entry in feed.entries:
            jobs.append({
                "title": entry.get("title", ""),
                "url": entry.get("link", ""),
                "location": entry.get("location", ""),
                "description": entry.get("summary", ""),
                "external_id": entry.get("id", entry.get("link", "")),
                "posted_date": entry.get("published", ""),
                "raw_data": dict(entry)
            })
        return jobs


class APIConnector(BaseConnector):
    """Connector for JSON API endpoints."""

    def __init__(self, company_name: str, config: Dict, api_url: str, params: Dict = None):
        super().__init__(company_name, config)
        self.api_url = api_url
        self.params = params or {}

    def fetch_jobs(self) -> List[Dict]:
        data = self.fetch_json(self.api_url)
        if not data:
            return []
        return self.parse_api_response(data)

    @abstractmethod
    def parse_api_response(self, data: Dict) -> List[Dict]:
        """Parse API response into normalized job list."""
        pass


def get_connector(company_name: str) -> BaseConnector:
    """Factory function to get connector instance."""
    from src.connectors.glovo import (
        GlovoConnector,
        UberEatsConnector,
        DeliverooConnector,
        ViaConnector,
        StuartConnector,
        JustEatTakeawayConnector,
        CabifyConnector,
        BlaBlaCarConnector,
        HeetchConnector,
        WoltConnector,
        FlinkConnector,
        JustEatTakeawayConnector,
        FreenowConnector,
        BlacklaneConnector,
        BoltConnector,
        UberConnector,
        LyftConnector,
        GetirConnector,
        GorillasConnector,
        InfoJobsConnector,
        LinkedInConnector,
        TecnoempleoConnector,
        MaltConnector,
        DomestikaConnector,
        FreelancerEsConnector,
        RandstadConnector,
        AdeccoConnector,
        ManpowerConnector,
        EttCatalunyaConnector,
        GrupoCritConnector,
        SynergieConnector,
        GiGroupConnector,
        KellyServicesConnector,
    )

    connectors = {
        "glovo": GlovoConnector,
        "uber_eats": UberEatsConnector,
        "cabify": CabifyConnector,
        "stuart": StuartConnector,
        "just_eat_takeaway": JustEatTakeawayConnector,
        "deliveroo": DeliverooConnector,
        "getir": GetirConnector,
        "gorillas": GorillasConnector,
        "infojobs": InfoJobsConnector,
        "linkedin": LinkedInConnector,
        "tecnoempleo": TecnoempleoConnector,
        "malt": MaltConnector,
        "domestika": DomestikaConnector,
        "freelancer_es": FreelancerEsConnector,
        "randstad": RandstadConnector,
        "adecco": AdeccoConnector,
        "manpower": ManpowerConnector,
        "ett_catalunya": EttCatalunyaConnector,
        "grupo_crit": GrupoCritConnector,
        "synergie": SynergieConnector,
        "gi_group": GiGroupConnector,
        "kelly_services": KellyServicesConnector,
        "freenow": FreenowConnector,
        "blacklane": BlacklaneConnector,
        "bolt": BoltConnector,
        "uber": UberConnector,
        "lyft": LyftConnector,
        "via": ViaConnector,
        "heetch": HeetchConnector,
        "wolt": WoltConnector,
        "flink": FlinkConnector,
        "blablacar": BlaBlaCarConnector,
    }

    conn_class = connectors.get(company_name)
    if not conn_class:
        logger.warning("connector_not_found", company=company_name)
        raise ValueError(f"No connector for {company_name}")

    conn = get_db()
    config_row = conn.execute("SELECT * FROM companies WHERE name = ?", (company_name,)).fetchone()
    conn.close()

    if not config_row:
        logger.warning("company_not_in_db", company=company_name)
        raise ValueError(f"Company {company_name} not in database")

    config = dict(config_row)
    if config_row["selector_config"]:
        config["selector_config"] = json.loads(config_row["selector_config"])

    return conn_class(company_name, config)