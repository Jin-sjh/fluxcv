"""
Backend API Client for fluxCV
封装所有后端 API 调用
"""

import requests
import json
from typing import Dict, List, Optional, Any
import os
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:7860")


class APIClient:
    """Backend API Client"""
    
    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request with error handling"""
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"error": str(e), "status": "error"}
    
    # ============ Chat API ============
    
    def chat(self, messages: List[Dict], job_type: Optional[str] = None, 
             user_id: Optional[str] = None, stream: bool = False) -> Dict:
        """AI chat for experience mining"""
        data = {
            "messages": messages,
            "job_type": job_type,
            "user_id": user_id,
            "stream": stream
        }
        return self._make_request("POST", "/api/chat", json=data)
    
    def extract_star(self, messages: List[Dict]) -> Dict:
        """Extract STAR structure from conversation"""
        return self._make_request("POST", "/api/chat/extract-star", json=messages)
    
    # ============ JD Analysis API ============
    
    def analyze_jd(self, jd_text: str, user_id: str) -> Dict:
        """Analyze JD and compare with user profile"""
        data = {"jd_text": jd_text, "user_id": user_id}
        return self._make_request("POST", "/api/jd/analyze", json=data)
    
    # ============ Resume API ============
    
    def generate_resume(self, user_id: str, jd_text: str, template: str = "standard") -> Dict:
        """Generate tailored resume based on JD"""
        data = {
            "user_id": user_id,
            "jd_text": jd_text,
            "template": template
        }
        return self._make_request("POST", "/api/resume/generate", json=data)
    
    def export_pdf(self, user_id: str, jd_text: str, template: str = "standard") -> bytes:
        """Export resume as PDF"""
        data = {
            "user_id": user_id,
            "jd_text": jd_text,
            "template": template
        }
        url = f"{self.base_url}/api/resume/export/pdf"
        response = self.session.post(url, json=data)
        response.raise_for_status()
        return response.content
    
    # ============ Gap Fill API ============
    
    def fill_gap(self, user_id: str, gap_skill: str, user_input: str) -> Dict:
        """Fill missing skill gap"""
        data = {
            "user_id": user_id,
            "gap_skill": gap_skill,
            "user_input": user_input
        }
        return self._make_request("POST", "/api/gap/fill", json=data)
    
    # ============ Optimization API ============
    
    def optimize_experience(self, original_text: str, context: str, 
                           target_keywords: List[str]) -> Dict:
        """Optimize experience description"""
        data = {
            "original_text": original_text,
            "context": context,
            "target_keywords": target_keywords
        }
        return self._make_request("POST", "/api/optimize", json=data)
    
    # ============ Profile API ============
    
    def get_profile(self, user_id: str) -> Dict:
        """Get user profile"""
        return self._make_request("GET", f"/api/profile/{user_id}")
    
    def update_profile(self, user_id: str, profile: Dict) -> Dict:
        """Update user profile"""
        return self._make_request("POST", f"/api/profile/{user_id}", json=profile)
    
    def add_experience(self, user_id: str, experience: Dict) -> Dict:
        """Add experience to user profile"""
        return self._make_request("POST", f"/api/profile/{user_id}/experiences", json=experience)
    
    def delete_experience(self, user_id: str, experience_id: str) -> Dict:
        """Delete experience from user profile"""
        return self._make_request("DELETE", f"/api/profile/{user_id}/experiences/{experience_id}")
    
    # ============ Health Check ============
    
    def health_check(self) -> Dict:
        """Check backend health"""
        return self._make_request("GET", "/health")


# Global API client instance
api_client = APIClient()
