import re
import requests
from typing import List, Dict, Any
from src.connectors import BaseConnector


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
        
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        })
        
        # Step 1: Get careers page to establish session and get CSRF token
        init_resp = self.client.get("https://www.uber.com/careers/", timeout=15)
        
        # Extract CSRF token from page
        import re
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
            "x-csrf-token": "",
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