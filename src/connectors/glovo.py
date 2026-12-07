"""
Glovo Careers Connector - Fetches jobs from Glovo career portal.
"""
import json
import re
from typing import List, Dict, Any
from selectolax.parser import HTMLParser

from src.connectors import BaseConnector


class GlovoConnector(BaseConnector):
    """Connector for Glovo careers - uses SmartRecruiters API via DeliveryHero."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        # Glovo/Glovo parent DeliveryHero uses SmartRecruiters
        self.api_url = "https://api.smartrecruiters.com/v1/companies/DeliveryHero/postings"
        self.detail_url = "https://jobs.smartrecruiters.com/oneclick-ui/company/DeliveryHero/publication/{}"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch jobs from SmartRecruiters API."""
        data = self.fetch_json(self.api_url)
        if not data:
            return []

        jobs = []
        for job in data.get("content", []):
            # Filter for Spain locations
            location = job.get("location", {})
            city = location.get("city", "")
            country = location.get("country", "")
            
            if not self._is_spain_location(city, country):
                continue

            ref = job.get("refNumber", "")
            jobs.append({
                "title": job.get("name", ""),
                "url": f"https://jobs.smartrecruiters.com/oneclick-ui/company/DeliveryHero/publication/{ref}",
                "location": f"{city}, {country}" if city and country else city or country,
                "description": job.get("description", ""),
                "external_id": ref,
                "posted_date": job.get("releasedDate", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, city: str, country: str) -> bool:
        """Check if location is in Spain."""
        spain_cities = ["madrid", "barcelona", "valencia", "sevilla", "zaragoza", "malaga",
                        "murcia", "palma", "bilbao", "alicante", "cordoba", "valladolid", "vigo", "gijon",
                        "hospitalet", "vitoria", "la coruna", "granada", "elche", "oviedo", "badalona",
                        "cartagena", "terrassa", "jaen", "sabadell", "mostoles", "alcala", "fuenlabrada",
                        "leganes", "pamplona", "almeria", "santander", "castellon", "burgos", "albacete",
                        "salamanca", "logrono", "huelva", "marbella", "lerida", "tarragona", "mataro",
                        "dos hermanas", "torrevieja", "moia", "vic", "manresa", "igualada", "vilafranca",
                        "sant cugat", "catalunya", "espana", "spain"]
        city_lower = city.lower()
        country_lower = country.lower()
        return "spain" in country_lower or "españa" in country_lower or any(city_lower == c for c in spain_cities)

    def _detect_workplace(self, job: Dict) -> str:
        """Detect workplace type from job data."""
        content = job.get("description", "").lower()
        if any(kw in content for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class UberEatsConnector(BaseConnector):
    """Connector for Uber Eats careers - uses Greenhouse board 'ubereats' as primary, falls back to Uber API."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/ubereats/jobs"
        self.uber_api_url = "https://www.uber.com/api/careers/v1/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        # Method A: Try Greenhouse public board API first (no auth required)
        data = self.fetch_json(self.greenhouse_url)
        if data and data.get("jobs"):
            return self._process_greenhouse_jobs(data)

        # Method B: Fallback to Uber internal API with session
        return self._fetch_via_uber_api()

    def _process_greenhouse_jobs(self, data: Dict) -> List[Dict[str, Any]]:
        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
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

    def _fetch_via_uber_api(self) -> List[Dict[str, Any]]:
        """Fallback: Use Uber internal API with session/cookies."""
        import requests
        import re
        
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        })
        
        # Step 1: Get careers page to establish session and get CSRF token
        init_resp = self.client.get("https://www.uber.com/careers/", timeout=15)
        
        # Extract CSRF token from page
        csrf_match = re.search(r'"csrfToken"\s*:\s*"([^"]+)"', init_resp.text)
        csrf_token = csrf_match.group(1) if csrf_match else ""
        
        # Step 2: Post to internal search API
        api_url = "https://www.uber.com/api/careers/v1/jobs"
        headers = {
            "Content-Type": "application/json",
            "x-csrf-token": csrf_token,
            "Referer": "https://www.uber.com/careers/",
            "Origin": "https://www.uber.com",
        }
        payload = {
            "limit": 100,
            "page": 0,
            "params": {
                "query": "Uber Eats",
                "location": ["Spain"],
                "department": ["Engineering", "Product", "Data", "Operations"],
            }
        }
        
        # Need to use the same session cookies
        session = requests.Session()
        session.cookies.update(self.client.cookies)
        
        resp = session.post("https://www.uber.com/api/careers/v1/jobs", json={
            "limit": 100,
            "page": 0,
            "params": {
                "query": "Uber Eats",
                "location": ["Spain"],
                "department": ["Engineering", "Product", "Data", "Operations"],
            }
        }, headers={
            "Content-Type": "application/json",
            "x-csrf-token": csrf_token,
            "Referer": "https://www.uber.com/careers/",
            "Origin": "https://www.uber.com",
        }, timeout=15)
        
        if resp.status_code == 200:
            data = resp.json()
            jobs = []
            for job in data.get("jobs", []):
                location = job.get("location", "")
                if not (self._is_spain_location(location) or "remote" in location.lower()):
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
        return []

    def _is_spain_location(self, location: str) -> bool:
        spain_cities = ["madrid", "barcelona", "valencia", "sevilla", "zaragoza", "malaga",
                        "moia", "vic", "manresa", "tarragona", "mataro", "vilafranca"]
        return any(city in location.lower() for city in spain_cities)

    def _detect_workplace(self, job: Dict) -> str:
        content = job.get("content", "").lower() if isinstance(job.get("content"), str) else ""
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class DeliverooConnector(BaseConnector):
    """Connector for Deliveroo careers - uses Greenhouse board 'deliveroo'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/deliveroo/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch jobs from Deliveroo's Greenhouse API."""
        data = self.fetch_json(self.greenhouse_url)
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
                "posted_date": job.get("updated_at", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class LyftConnector(BaseConnector):
    """Connector for Lyft careers - uses Greenhouse board 'lyft'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/lyft/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            # Filter for Spain and remote
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class ViaConnector(BaseConnector):
    """Connector for Via careers - uses Greenhouse board 'via'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/via/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class StuartConnector(BaseConnector):
    """Connector for Stuart careers - uses Lever."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        # Stuart uses Lever - need correct company slug
        self.lever_company = "stuart"
        self.lever_url = f"https://api.lever.co/v0/postings/{self.lever_company}?mode=json"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.lever_url)
        if not data:
            return []

        jobs = []
        for job in data:
            location = job.get("categories", {}).get("location", "")
            if not self._is_spain_location(location):
                continue

            jobs.append({
                "title": job.get("text", ""),
                "url": job.get("hostedUrl", ""),
                "location": location,
                "description": job.get("descriptionPlain", ""),
                "external_id": job.get("id", ""),
                "posted_date": job.get("createdAt", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class GetirConnector(BaseConnector):
    """Connector for Getir careers - uses Greenhouse board 'getir'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/getir/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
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
                "posted_date": job.get("updated_at", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class GorillasConnector(BaseConnector):
    """Connector for Gorillas careers - uses Greenhouse board 'gorillas'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/gorillas/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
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
                "posted_date": job.get("updated_at", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class InfoJobsConnector(BaseConnector):
    """Connector for InfoJobs (Spain's largest job board)."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        from urllib.parse import quote
        keywords = ["backend", "fullstack", "devops", "python", "java", "javascript", "react", "node"]
        location = "barcelona"
        all_jobs = []

        for kw in keywords:
            rss_url = f"https://www.infojobs.net/rss.ij?keyword={quote(kw)}&location={quote(location)}&radius=50"
            jobs = self._fetch_rss(rss_url)
            all_jobs.extend(jobs)

        seen = set()
        unique = []
        for job in all_jobs:
            if job["url"] not in seen:
                seen.add(job["url"])
                unique.append(job)
        return unique[:50]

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
        return []


class TecnoempleoConnector(BaseConnector):
    """Connector for Tecnoempleo."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        from urllib.parse import quote
        keywords = ["backend", "fullstack", "devops", "python", "java", "javascript", "react", "node"]
        location = "barcelona"
        all_jobs = []

        for kw in keywords:
            rss_url = f"https://www.tecnoempleo.com/rss.ij?keyword={quote(kw)}&location={quote(location)}&radius=50"
            jobs = self._fetch_rss(rss_url)
            all_jobs.extend(jobs)

        seen = set()
        unique = []
        for job in all_jobs:
            if job["url"] not in seen:
                seen.add(job["url"])
                unique.append(job)
        return unique[:50]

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


class MaltConnector(BaseConnector):
    """Connector for Malt (freelance marketplace)."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        tree = self.fetch_html("https://www.malt.es/projets")
        if not tree:
            return []
        jobs = []
        for card in tree.css(self.selectors.get("list", ".project-card")):
            parsed = self.parse_job_card(card, self.selectors)
            if parsed and "spain" in parsed["location"].lower():
                parsed["region"] = "ES"
                parsed["workplace_type"] = "remote"
                jobs.append(parsed)
        return jobs


class DomestikaConnector(BaseConnector):
    """Connector for Domestika (creative jobs)."""

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        tree = self.fetch_html("https://www.domestika.org/es/jobs")
        if not tree:
            return []
        jobs = []
        for card in tree.css(self.selectors.get("list", ".job-card")):
            parsed = self.parse_job_card(card, self.selectors)
            if parsed:
                parsed["region"] = "ES"
                parsed["workplace_type"] = "hybrid"
                jobs.append(parsed)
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
                "title": entry.get("title", ""),
                "url": entry.get("link", ""),
                "location": "Remote",
                "description": entry.get("summary", ""),
                "external_id": entry.get("id", entry.get("link", "")),
                "posted_date": entry.get("published", ""),
                "region": "ES",
                "workplace_type": "remote",
                "raw_data": dict(entry)
            })
        return jobs


class RandstadConnector(BaseConnector):
    """Connector for Randstad."""
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        import feedparser
        rss_url = "https://www.randstad.es/rss.xml"
        feed = feedparser.parse(rss_url)
        jobs = []
        for entry in feed.entries:
            location = entry.get("location", "Spain")
            if "spain" in location.lower() or "españa" in location.lower():
                jobs.append({
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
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
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "location": location,
                    "description": entry.get("summary", ""),
                    "external_id": entry.get("id", entry.get("link", "")),
                    "region": "ES",
                    "workplace_type": "hybrid",
                    "raw_data": dict(entry)
                })
        return jobs


class CabifyConnector(BaseConnector):
    """Connector for Cabify careers - uses Greenhouse board 'cabify'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/cabify/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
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
                "posted_date": job.get("updated_at", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class BlaBlaCarConnector(BaseConnector):
    """Connector for BlaBlaCar careers - uses Lever."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.lever_company = "blablacar"
        self.lever_url = f"https://api.lever.co/v0/postings/{self.lever_company}?mode=json"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.lever_url)
        if not data:
            return []

        jobs = []
        for job in data:
            location = job.get("categories", {}).get("location", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("text", ""),
                "url": job.get("hostedUrl", ""),
                "location": location,
                "description": job.get("descriptionPlain", ""),
                "external_id": job.get("id", ""),
                "posted_date": job.get("createdAt", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("descriptionPlain", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class HeetchConnector(BaseConnector):
    """Connector for Heetch careers - uses Lever."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.lever_company = "heetch"
        self.lever_url = f"https://api.lever.co/v0/postings/{self.lever_company}?mode=json"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.lever_url)
        if not data:
            return []

        jobs = []
        for job in data:
            location = job.get("categories", {}).get("location", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("text", ""),
                "url": job.get("hostedUrl", ""),
                "location": location,
                "description": job.get("descriptionPlain", ""),
                "external_id": job.get("id", ""),
                "posted_date": job.get("createdAt", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("descriptionPlain", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class WoltConnector(BaseConnector):
    """Connector for Wolt careers - uses SmartRecruiters."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.api_url = "https://api.smartrecruiters.com/v1/companies/Wolt/postings"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.api_url)
        if not data:
            return []

        jobs = []
        for job in data.get("content", []):
            location = job.get("location", {})
            city = location.get("city", "")
            country = location.get("country", "")
            
            if not (self._is_spain_location(city, country) or "remote" in str(country).lower()):
                continue

            ref = job.get("refNumber", "")
            jobs.append({
                "title": job.get("name", ""),
                "url": f"https://jobs.smartrecruiters.com/oneclick-ui/company/Wolt/publication/{ref}",
                "location": f"{city}, {country}" if city and country else city or country,
                "description": job.get("description", ""),
                "external_id": ref,
                "posted_date": job.get("releasedDate", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, city: str, country: str) -> bool:
        spain_cities = ["madrid", "barcelona", "valencia", "sevilla", "zaragoza", "malaga",
                        "murcia", "palma", "las palmas", "bilbao", "alicante", "cordoba",
                        "valladolid", "vigo", "gijon", "hospitalet", "vitoria", "la coruna",
                        "granada", "elche", "oviedo", "badalona", "cartagena", "terrassa",
                        "jaen", "sabadell", "mostoles", "alcala", "fuenlabrada", "leganes",
                        "pamplona", "almeria", "santander", "castellon", "burgos", "albacete",
                        "salamanca", "logrono", "huelva", "marbella", "lerida", "tarragona",
                        "mataro", "dos hermanas", "torrevieja"]
        city_lower = city.lower()
        country_lower = country.lower()
        return "spain" in country_lower or "españa" in country_lower or any(city_lower == c for c in spain_cities)

    def _detect_workplace(self, job: Dict) -> str:
        content = job.get("description", "").lower()
        if any(kw in content for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class FlinkConnector(BaseConnector):
    """Connector for Flink careers - uses SmartRecruiters."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.api_url = "https://api.smartrecruiters.com/v1/companies/Flink/postings"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.api_url)
        if not data:
            return []

        jobs = []
        for job in data.get("content", []):
            location = job.get("location", {})
            city = location.get("city", "")
            country = location.get("country", "")
            
            if not (self._is_spain_location(city, country) or "remote" in str(country).lower()):
                continue

            ref = job.get("refNumber", "")
            jobs.append({
                "title": job.get("name", ""),
                "url": f"https://jobs.smartrecruiters.com/oneclick-ui/company/Flink/publication/{ref}",
                "location": f"{city}, {country}" if city and country else city or country,
                "description": job.get("description", ""),
                "external_id": ref,
                "posted_date": job.get("releasedDate", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, city: str, country: str) -> bool:
        spain_cities = ["madrid", "barcelona", "valencia", "sevilla", "zaragoza", "malaga",
                        "murcia", "palma", "las palmas", "bilbao", "alicante", "cordoba",
                        "valladolid", "vigo", "gijon", "hospitalet", "vitoria", "la coruna",
                        "granada", "elche", "oviedo", "badalona", "cartagena", "terrassa",
                        "jaen", "sabadell", "mostoles", "alcala", "fuenlabrada", "leganes",
                        "pamplona", "almeria", "santander", "castellon", "burgos", "albacete",
                        "salamanca", "logrono", "huelva", "marbella", "lerida", "tarragona",
                        "mataro", "dos hermanas", "torrevieja"]
        city_lower = city.lower()
        country_lower = country.lower()
        return "spain" in country_lower or "españa" in country_lower or any(city_lower == c for c in spain_cities)

    def _detect_workplace(self, job: Dict) -> str:
        content = job.get("description", "").lower()
        if any(kw in content for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class JustEatTakeawayConnector(BaseConnector):
    """Connector for Just Eat Takeaway careers - uses Workday public CXS endpoint."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        # Workday public candidate experience (cxs) endpoint
        self.tenant = "justeattakeaway"
        self.instance = "wd3"
        self.site_id = "JET_Careers"
        self.workday_url = f"https://{self.tenant}.wd5.myworkdayjobs.com/wday/cxs/{self.tenant}/{self.site_id}/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch jobs from Just Eat Takeaway's Workday public CXS endpoint."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Origin": f"https://{self.tenant}.wd5.myworkdayjobs.com",
            "Referer": f"https://{self.tenant}.wd5.myworkdayjobs.com/{self.site_id}",
        }
        
        payload = {
            "appliedFacets": {},
            "limit": 100,
            "offset": 0,
            "searchText": "",
        }
        
        data = self._fetch_workday_json(self.workday_url, payload)
        if not data:
            return []

        jobs = []
        for posting in data.get("jobPostings", []):
            location = posting.get("locationsText", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            external_path = posting.get("externalPath", "")
            url = f"https://{self.tenant}.wd5.myworkdayjobs.com{external_path}" if external_path else ""

            jobs.append({
                "title": posting.get("title", ""),
                "url": url,
                "location": location,
                "description": posting.get("jobDescription", ""),
                "external_id": posting.get("bulletFields", [{}])[0].get("value", "") if posting.get("bulletFields") else "",
                "posted_date": posting.get("postedOn", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(posting),
                "raw_data": posting
            })

        return jobs

    def _fetch_workday_json(self, url: str, payload: Dict) -> Dict:
        """Fetch JSON from Workday CXS endpoint."""
        try:
            resp = self.client.post(self.workday_url, json=payload, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Origin": f"https://{self.tenant}.wd5.myworkdayjobs.com",
                "Referer": f"https://{self.tenant}.wd5.myworkdayjobs.com/{self.site_id}",
            }, timeout=15)
            
            if resp.status_code == 200:
                return resp.json()
            else:
                print(f"Workday API error: {resp.status_code} - {resp.text[:200]}")
                return {}
        except Exception as e:
            print(f"Workday fetch error: {e}")
            return {}

    def _is_spain_location(self, location: str) -> bool:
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

    def _detect_workplace(self, posting: Dict) -> str:
        content = posting.get("jobDescription", "").lower()
        if any(kw in content for kw in ["remote", "remoto", "teletrabajo", "work from home"]):
            return "remote"
        elif any(kw in content for kw in ["hybrid", "híbrido", "flexible"]):
            return "hybrid"
        return "onsite"


class FreenowConnector(BaseConnector):
    """Connector for Freenow careers - uses Greenhouse board 'freenow'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/freenow/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class BlacklaneConnector(BaseConnector):
    """Connector for Blacklane careers - uses Greenhouse board 'blacklane'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/blacklane/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class BoltConnector(BaseConnector):
    """Connector for Bolt careers - uses Ashby public posting API."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        # Ashby public posting API endpoint for Bolt
        self.ashby_url = "https://api.ashbyhq.com/posting-api/job-board/bolt.eu?includeCompensation=true"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Fetch jobs from Bolt's Ashby public API."""
        data = self.fetch_json(self.ashby_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("jobUrl", ""),
                "location": location,
                "description": job.get("description", ""),
                "external_id": job.get("id", ""),
                "posted_date": job.get("publishedAt", ""),
                "region": "ES",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("description", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class UberConnector(BaseConnector):
    """Connector for Uber careers - uses Oracle Recruiting Cloud."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.api_url = "https://www.uber.com/api/careers/v1/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        params = {"location": "Europe", "exclude": "Spain", "limit": 100}
        data = self.fetch_json("https://www.uber.com/api/careers/v1/jobs", params=params)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", "")
            if not ("remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": f"https://www.uber.com/careers/list/{job.get('id', '')}",
                "location": location,
                "description": job.get("description", ""),
                "external_id": str(job.get("id", "")),
                "region": "EU",
                "workplace_type": job.get("workplace_type", "onsite"),
                "raw_data": job
            })
        return jobs


class FreenowConnector(BaseConnector):
    """Connector for Freenow careers - uses Greenhouse board 'freenow'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/freenow/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"


class BlacklaneConnector(BaseConnector):
    """Connector for Blacklane careers - uses Greenhouse board 'blacklane'."""

    def __init__(self, company_name: str, config: Dict[str, Any]):
        super().__init__(company_name, config)
        self.greenhouse_url = "https://boards-api.greenhouse.io/v1/boards/blacklane/jobs"

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        data = self.fetch_json(self.greenhouse_url)
        if not data:
            return []

        jobs = []
        for job in data.get("jobs", []):
            location = job.get("location", {}).get("name", "")
            if not (self._is_spain_location(location) or "remote" in location.lower()):
                continue

            jobs.append({
                "title": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "location": location,
                "description": job.get("content", ""),
                "external_id": str(job.get("id", "")),
                "posted_date": job.get("updated_at", ""),
                "region": "EU",
                "workplace_type": self._detect_workplace(job),
                "raw_data": job
            })

        return jobs

    def _is_spain_location(self, location: str) -> bool:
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
        content = job.get("content", "").lower()
        if "remote" in content:
            return "remote"
        elif "hybrid" in content:
            return "hybrid"
        return "onsite"