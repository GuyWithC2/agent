import re
import requests
from typing import List, Dict, Any
from src.connectors import BaseConnector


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
            url = f"https://justeattakeaway.wd5.myworkdayjobs.com{external_path}" if external_path else ""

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
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Origin": f"https://{self.tenant}.wd5.myworkdayjobs.com",
            "Referer": f"https://{self.tenant}.wd5.myworkdayjobs.com/{self.site_id}",
        }
        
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