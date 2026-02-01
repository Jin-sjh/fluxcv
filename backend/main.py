"""
Project Prism - Backend API
FastAPI + Pydantic + OpenAI
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = FastAPI(
    title="fluxCV API",
    description="AI-powered resume assistant backend",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ Pydantic Models ============

class StarExperience(BaseModel):
    """STAR structured experience"""
    situation: str = Field(..., description="背景/情境")
    task: str = Field(..., description="任务/目标")
    action: str = Field(..., description="行动/措施")
    result: str = Field(..., description="结果/成果")
    tags: List[str] = Field(default=[], description="技能标签")


class Experience(BaseModel):
    """User experience entry"""
    id: str
    type: Literal["internship", "project", "campus", "other"]
    company: str
    role: str
    time: str
    raw_input: str
    refined_content: StarExperience
    tags: List[str]


class UserProfile(BaseModel):
    """User master profile"""
    user_id: str
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    education: Optional[dict] = None
    experiences: List[Experience] = []
    skills: List[str] = []


class ChatMessage(BaseModel):
    """Chat message"""
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """Chat request"""
    messages: List[ChatMessage]
    job_type: Optional[str] = None
    user_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat response"""
    message: ChatMessage
    star_extracted: Optional[StarExperience] = None


class JDAnalysisRequest(BaseModel):
    """JD analysis request"""
    jd_text: str
    user_id: str


class JDAnalysisResult(BaseModel):
    """JD analysis result"""
    keywords: List[str] = Field(..., description="提取的关键词")
    hard_skills: List[str] = Field(..., description="硬技能要求")
    soft_skills: List[str] = Field(..., description="软素质要求")
    matched_skills: List[str] = Field(..., description="已匹配的技能")
    gaps: List[str] = Field(..., description="能力缺口")
    score: int = Field(..., ge=0, le=100, description="匹配度分数")


class ResumeGenerateRequest(BaseModel):
    """Resume generation request"""
    user_id: str
    jd_text: str
    template: Optional[str] = "standard"


class ResumeContent(BaseModel):
    """Generated resume content"""
    name: str
    contact: dict
    education: dict
    experiences: List[dict]
    skills: List[str]
    match_score: int
    highlights: List[str]


class ResumeGenerateResponse(BaseModel):
    """Resume generation response"""
    resume: ResumeContent
    suggestions: List[str]


class GapFillRequest(BaseModel):
    """Gap fill request"""
    user_id: str
    gap_skill: str
    user_input: str


# ============ API Endpoints ============

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "fluxCV API",
        "version": "1.0.0",
    }


@app.get("/health")
async def health_check():
    """Health check"""
    return {"status": "healthy"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Chat endpoint for AI interview (Agent A - The Miner)
    
    This endpoint handles the conversational experience mining.
    In production, this would integrate with OpenAI/Claude API.
    """
    # TODO: Integrate with OpenAI API using Instructor for structured output
    
    # Mock response for now
    last_message = request.messages[-1].content if request.messages else ""
    
    # Simple mock logic
    if len(last_message) < 10:
        response_content = "展开说说？这点特重要！"
    elif "数据" in last_message or "分析" in last_message:
        response_content = "不错！数据思维很重要。具体用了什么工具？Excel还是SQL？"
    else:
        response_content = "有意思！然后呢？最后结果怎么样？"
    
    return ChatResponse(
        message=ChatMessage(role="assistant", content=response_content),
        star_extracted=None,
    )


@app.post("/api/chat/extract-star", response_model=StarExperience)
async def extract_star(messages: List[ChatMessage]):
    """
    Extract STAR structure from conversation
    
    This endpoint takes the conversation history and extracts
    structured STAR format using AI.
    """
    # TODO: Use Instructor + OpenAI to extract STAR structure
    
    # Mock STAR extraction
    return StarExperience(
        situation="负责校园社团招新工作",
        task="需要在两周内招募50名新成员",
        action="设计线上线下联动方案，制作宣传物料，组织3场宣讲会",
        result="最终招募68人，超额完成36%，社团活跃度提升40%",
        tags=["活动策划", "团队协作", "执行力"],
    )


@app.post("/api/jd/analyze", response_model=JDAnalysisResult)
async def analyze_jd(request: JDAnalysisRequest):
    """
    Analyze JD and compare with user profile (Agent B - The Bridge)
    
    Extracts keywords from JD and identifies gaps.
    """
    # TODO: Implement JD parsing and gap analysis
    
    # Mock analysis
    return JDAnalysisResult(
        keywords=["数据分析", "SQL", "用户增长", "活动策划", "社群运营"],
        hard_skills=["SQL", "Excel", "数据分析"],
        soft_skills=["沟通能力", "执行力", "抗压能力"],
        matched_skills=["数据分析", "活动策划", "社群运营"],
        gaps=["SQL", "用户增长"],
        score=72,
    )


@app.post("/api/resume/generate", response_model=ResumeGenerateResponse)
async def generate_resume(request: ResumeGenerateRequest):
    """
    Generate tailored resume based on JD (Agent B - The Tailor)
    
    Generates a customized resume highlighting relevant experiences.
    """
    # TODO: Implement resume generation logic
    
    # Mock resume generation
    resume_content = ResumeContent(
        name="张三",
        contact={
            "phone": "138****8888",
            "email": "zhangsan@email.com",
        },
        education={
            "school": "某某大学",
            "major": "计算机科学与技术",
            "degree": "本科",
            "time": "2021.09 - 2025.06",
        },
        experiences=[
            {
                "company": "某某科技公司",
                "role": "产品运营实习生",
                "time": "2024.06 - 2024.09",
                "bullets": [
                    "负责社群运营工作，制定 SOP 流程，管理 5 个微信群共 2000+ 用户",
                    "策划并执行 3 场线上活动，累计参与人数 5000+，转化率提升 25%",
                    "通过数据分析优化推送策略，用户留存率从 40% 提升至 55%",
                ],
            },
        ],
        skills=["数据分析", "SQL", "Axure", "Excel", "用户调研", "项目管理"],
        match_score=85,
        highlights=["命中核心技能：数据分析", "经历包含量化数据"],
    )
    
    return ResumeGenerateResponse(
        resume=resume_content,
        suggestions=["建议补充 SQL 相关项目经历"],
    )


@app.post("/api/gap/fill")
async def fill_gap(request: GapFillRequest):
    """
    Handle gap filling from user input
    
    Takes user input about a missing skill and converts it to
    structured experience.
    """
    # TODO: Implement gap filling logic
    
    return {
        "success": True,
        "message": "经历已补充",
        "extracted_experience": {
            "situation": "为了完成课程项目",
            "task": "需要分析大量数据",
            "action": "自学 SQL，使用 Excel 进行数据清洗和分析",
            "result": "成功完成数据分析报告，获得优秀成绩",
            "tags": ["SQL", "数据分析", "快速学习"],
        },
    }


@app.get("/api/profile/{user_id}", response_model=UserProfile)
async def get_profile(user_id: str):
    """Get user profile"""
    # TODO: Fetch from Supabase
    
    return UserProfile(
        user_id=user_id,
        name="张三",
        experiences=[],
        skills=[],
    )


@app.post("/api/profile/{user_id}/experiences")
async def add_experience(user_id: str, experience: Experience):
    """Add experience to user profile"""
    # TODO: Save to Supabase
    
    return {"success": True, "experience_id": experience.id}


@app.post("/api/resume/export/pdf")
async def export_pdf(request: ResumeGenerateRequest):
    """
    Export resume as PDF using Playwright
    
    Renders the resume HTML and converts to PDF.
    """
    # TODO: Implement PDF generation with Playwright
    
    return {"message": "PDF export not yet implemented"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
