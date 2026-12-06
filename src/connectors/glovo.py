"""
Glovo Careers Connector - Fetches jobs from Glovo career portal.
"""
import json
import re
from typing import List, Dict, Any
from selectolax.parser import HTMLParser

from src.connectors import BaseConnector


class GlovoConnector(BaseConnector):
    """Connector for Glovo careers (careers.glovoapp.com)."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        # Glovo uses Greenhouse boards
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/glovo/jobs"
        self.detail_url = "https://boards-api.greenhouse.io/v1/boards/glovo/jobs/{}"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch jobs from Glovo's Greenhouse API."""
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            # Filter for Spain locations
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
        """Check if location is in Spain."""
        spain_keywords = ["spain", "españa", "madrid", "barcelona", "valencia", "sevilla",
                          "zaragoza", "malaga", "murcia", "palma", "las palmas", "bilbao",
                          "alicante", "cordoba", "valladolid", "vigo", "gijon", "hospitalet",
                          "vitoria", "la coruna", "granada", "elche", "oviedo", "badalona",
                          "cartagena", "terrassa", "jaen", "sabadell", "mostoles", "alcala",
                          "fuenlabrada", "leganes", "gijon", "pamplona", "almeria", "santander",
                          "castellon", "burgos", "albacete", "salamanca", "logrono", "huelva",
                          "marbella", "lerida", "tarragona", "mataro", "dos hermanas", "torrevieja",
                          "moia", "vic", "manresa", "igualada", "vilafranca", "sant cugat"]
        location_lower = location.lower()
        return any(kw in location_lower for kw in spain_keywords)

    def _detect_workplace(self, job: Dict) -> str:
        """Detect workplace type from job data."""
        content = job.get("content", "").lower()
        departments = job.get("departments", [])
        dept_str = " ".join(departments).lower()

        if any(kw in content + dept_str for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content + dept_str for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class UberEatsConnector(BaseConnector):
    """Connector for Uber Eats careers."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.api_url = "https://www.uber.com/api/careers/v1/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        params = {
            "location": "Spain",
            "department": "Engineering,Product,Data,Operations",
            "limit": 100
        }
        data = self.fetch_json(self.api_url, params=params)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", "")
            if not self._is_spain_location(location):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": f"https://www.uber.com/careers/list/{job.get('id', '')}",
                "location": location,
                "description": job.get("description", ""),
                "external_id": str(job.get("id", "")),
                "region": "ES",
                "workplace_type": job.get("workplace_type", "onsite"),
                "raw_data": job
            })
        return jobs

    def _is_spain_location(self, location: str) -> bool:
        spain_cities = ["madrid", "barcelona", "valencia", "sevilla", "zaragoza", "malaga",
                        "moia", "vic", "manresa", "tarragona", "mataro", "vilafranca"]
        return any(city in location.lower() for city in spain_cities)


class CabifyConnector(BaseConnector):
    """Connector for Cabify careers."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        tree = self.fetch_html("https://jobs.cabify.com")
        if not tree:
            return []

        jobs = []
        for card in tree.css(self.selectors.get("list", ".position")):
            parsed = self.parse_job_card(card, self.selectors)
            if parsed:
                if self._is_spain_location(parsed["location"]):
                    parsed["region"] = "ES"
                    parsed["workplace_type"] = "hybrid"  # Cabify is mostly hybrid
                    jobs.append(parsed)
        return jobs

    def _is_spain_location(self, location: str) -> bool:
        spain_keywords = ["spain", "españa", "madrid", "barcelona", "valencia", "moia"]
        return any(kw in location.lower() for kw in spain_keywords)


class BoltConnector(BaseConnector):
    """Connector for Bolt careers."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        # Bolt uses Greenhouse
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/bolt/jobs")
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })
        return jobs

    def _is_spain_location(self, location: str) -> bool:
        spain_keywords = ["spain", "españa", "madrid", "barcelona", "valencia"]
        return any(kw in location.lower() for kw in spain_keywords)

    def _detect_workplace(self, job: Dict) -> str:
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class InfoJobsConnector(BaseConnector):
    """Connector for InfoJobs (Spain's largest job board)."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        # InfoJobs has RSS feeds for searches
        # Example: https://www.infojobs.net/rss.ij?keyword=backend&location=barcelona
        from urllib.parse import quote
        keywords = ["backend", "fullstack", "devops", "python", "java", "javascript", "react", "node"]
        location = "barcelona"
        all_jobs = []

        for kw in keywords:
            rss_url = f"https://www.infojobs.net/rss.ij?keyword={quote(kw)}&location={quote(location)}&radius=50"
            jobs = self._fetch_rss(rss_url)
            all_jobs.extend(jobs)

        # Deduplicate by URL
        seen = set()
        unique = []
        for job in all_jobs:
            if job["url"] not in seen:
                seen.add(job["url"])
                unique.append(job)
        return unique[:50]  # Limit per run

    def _fetch_rss(self, url: str) -> List[Dict]:
        import feedparser
        feed = feedparser.parse(url)
        jobs = []
        for entry in feed.entries:
            jobs.append({
                "title": entry.get("title", ""),
                "url": entry.get("link", ""),
                "location": entry.get("location", "Barcelona"),
                "description": entry.get("summary", ""),
                "external_id": entry.get("id", entry.get("link", "")),
                "posted_date": entry.get("published", ""),
                "region": "ES",
                "workplace_type": "hybrid",
                "raw_data": dict(entry)
            })
        return jobs


class LinkedInConnector(BaseConnector):
    """Connector for LinkedIn Jobs (limited - requires auth for full access)."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        # LinkedIn blocks automated access - use RSS or manual export
        # This is a placeholder for RSS-based approach
        rss_url = "https://www.linkedin.com/jobs/search/?keywords=backend%20developer&location=Spain&position=1&pageNum=0&f_TPR=r86400"
        # Note: Real implementation needs auth or manual CSV import
        return []


# EU connectors (similar pattern)
class UberEUConnector(BaseConnector):
    """Uber careers for EU excluding Spain."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        params = {"location": "Europe", "exclude": "Spain", "limit": 100}
        data = self.fetch_json("https://www.uber.com/api/careers/v1/jobs", params=params)
        if not data:
            return []
        jobs = []
        for job in data.get("jobs", []):
            jobs.append({
                "title": job.get("title", ""),
                "url": f"https://www.uber.com/careers/list/{job.get('id', '')}",
                "location": job.get("location", ""),
                "description": job.get("description", ""),
                "external_id": str(job.get("id", "")),
                "region": "EU",
                "workplace_type": job.get("workplace_type", "onsite"),
                "raw_data": job
            })
        return jobs


class BoltEUConnector(BaseConnector):
    """Bolt careers for EU."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/bolt/jobs")
        if not data:
            return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "").lower()
            if "spain" in location or "españa" in location:
                continue
            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "region": "EU",
                "workplace_type": "hybrid",
                "raw_data": job
            })
        return jobs


# === Additional Spain Connectors ===

class StuartConnector(BaseConnector):
    """Connector for Stuart careers."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/stuart/jobs")
        if not data: return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location): continue
            jobs.append({
                "title": job.get("title", ""), "url": job.get("absolute_url", ""),
                "location": location, "description": job.get("content", ""),
                "external_id": str(job.get("id", "")), "region": "ES",
                "workplace_type": "hybrid", "raw_data": job
            })
        return jobs
    def _is_spain_location(self, loc): return any(kw in loc.lower() for kw in ["spain", "españa", "madrid", "barcelona", "valencia"])


class JustEatConnector(BaseConnector):
    """Connector for Just Eat Takeaway careers."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/justeattakeaway/jobs")
        if not data: return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location): continue
            jobs.append({
                "title": job.get("title", ""), "url": job.get("absolute_url", ""),
                "location": location, "description": job.get("content", ""),
                "external_id": str(job.get("id", "")), "region": "ES",
                "workplace_type": "hybrid", "raw_data": job
            })
        return jobs
    def _is_spain_location(self, loc): return any(kw in loc.lower() for kw in ["spain", "españa", "madrid", "barcelona", "valencia"])


class DeliverooConnector(BaseConnector):
    """Connector for Deliveroo careers."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/deliveroo/jobs")
        if not data: return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location): continue
            jobs.append({
                "title": job.get("title", ""), "url": job.get("absolute_url", ""),
                "location": location, "description": job.get("content", ""),
                "external_id": str(job.get("id", "")), "region": "ES",
                "workplace_type": "hybrid", "raw_data": job
            })
        return jobs
    def _is_spain_location(self, loc): return any(kw in loc.lower() for kw in ["spain", "españa", "madrid", "barcelona", "valencia"])


class GetirConnector(BaseConnector):
    """Connector for Getir careers."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/getir/jobs")
        if not data: return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location): continue
            jobs.append({
                "title": job.get("title", ""), "url": job.get("absolute_url", ""),
                "location": location, "description": job.get("content", ""),
                "external_id": str(job.get("id", "")), "region": "ES",
                "workplace_type": "hybrid", "raw_data": job
            })
        return jobs
    def _is_spain_location(self, loc): return any(kw in loc.lower() for kw in ["spain", "españa", "madrid", "barcelona", "valencia"])


class GorillasConnector(BaseConnector):
    """Connector for Gorillas careers."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json("https://boards-api.greenhouse.io/v1/boards/gorillas/jobs")
        if not data: return []
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not self._is_spain_location(location): continue
            jobs.append({
                "title": job.get("title", ""), "url": job.get("absolute_url", ""),
                "location": location, "description": job.get("content", ""),
                "external_id": str(job.get("id", "")), "region": "ES",
                "workplace_type": "hybrid", "raw_data": job
            })
        return jobs
    def _is_spain_location(self, loc): return any(kw in loc.lower() for kw in ["spain", "españa", "madrid", "barcelona", "valencia"])


class TecnoempleoConnector(BaseConnector):
    """Connector for Tecnoempleo (RSS)."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        from urllib.parse import quote
        keywords = ["backend", "fullstack", "devops", "python", "java", "javascript", "react", "node"]
        location = "barcelona"
        all_jobs = []
        for kw in keywords:
            rss_url = f"https://www.tecnoempleo.com/rss.ij?keyword={quote(kw)}&location={quote(location)}&radius=50"
            feed = feedparser.parse(rss_url)
            for entry in feed.entries:
                all_jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": entry.get("location", "Barcelona"), "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        seen = set(); unique = []
        for job in all_jobs:
            if job["url"] not in seen: seen.add(job["url"]); unique.append(job)
        return unique[:50]


class MaltConnector(BaseConnector):
    """Connector for Malt (freelance marketplace)."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        tree = self.fetch_html("https://www.malt.es/projets")
        if not tree: return []
        jobs = []
        for card in tree.css(self.selectors.get("list", ".project-card")):
            parsed = self.parse_job_card(card, self.selectors)
            if parsed and "spain" in parsed["location"].lower():
                parsed["region"] = "ES"; parsed["workplace_type"] = "remote"; jobs.append(parsed)
        return jobs


class DomestikaConnector(BaseConnector):
    """Connector for Domestika (creative jobs)."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        tree = self.fetch_html("https://www.domestika.org/es/jobs")
        if not tree: return []
        jobs = []
        for card in tree.css(self.selectors.get("list", ".job-card")):
            parsed = self.parse_job_card(card, self.selectors)
            if parsed:
                parsed["region"] = "ES"; parsed["workplace_type"] = "hybrid"; jobs.append(parsed)
        return jobs


class FreelancerEsConnector(BaseConnector):
    """Connector for Freelancer.es"""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        from urllib.parse import quote
        rss_url = "https://www.freelancer.es/rss/jobs.rss"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            jobs.append({
                "title": entry.get("title", ""), "url": entry.get("link", ""),
                "location": "Remote", "description": entry.get("summary", ""),
                "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                "workplace_type": "remote", "raw_data": dict(entry)
            })
        return jobs


# === ETT Connectors ===

class RandstadConnector(BaseConnector):
    """Connector for Randstad."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        from urllib.parse import quote
        rss_url = "https://www.randstad.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class AdeccoConnector(BaseConnector):
    """Connector for Adecco."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.adecco.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class ManpowerConnector(BaseConnector):
    """Connector for Manpower."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.manpower.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class EttCatalunyaConnector(BaseConnector):
    """Connector for ETT Catalunya."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.ettcatalunya.com/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Catalunya")
            if "catalunya" in location.lower() or "barcelona" in location.lower() or "tarragona" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class GrupoCritConnector(BaseConnector):
    """Connector for Grupo Crit."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.grupocrit.com/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower() or "madrid" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class SynergieConnector(BaseConnector):
    """Connector for Synergie."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.synergie.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class GiGroupConnector(BaseConnector):
    """Connector for Gi Group."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.gigroup.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs


class KellyServicesConnector(BaseConnector):
    """Connector for Kelly Services."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.kellyservices.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""), "url": entry.get("link", ""),
                    "location": location, "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")), "region": "ES",
                    "workplace_type": "hybrid", "raw_data": dict(entry)
                })
        return jobs