"""
Chat API Routes
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    job_type: Optional[str] = None
    user_id: Optional[str] = None
    stream: bool = False

@router.post("/chat")
async def chat(request: ChatRequest):
    """Chat endpoint"""
    return {
        "success": True,
        "message": "Chat functionality will be implemented here"
    }

@router.post("/chat/extract-star")
async def extract_star(request: ChatRequest):
    """Extract STAR from chat"""
    return {
        "success": True,
        "star": {
            "situation": "",
            "task": "",
            "action": "",
            "result": ""
        }
    }
