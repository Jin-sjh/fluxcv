"""
fluxCV (千面CV) - Backend API
FastAPI + Pydantic + OpenAI + Instructor

AI-powered resume assistant backend
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Literal, AsyncGenerator
import os
import json
import asyncio
from datetime import datetime
from dotenv import load_dotenv
import instructor
from openai import OpenAI, AsyncOpenAI
import uuid

# Import database module
from database import Database

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="fluxCV API",
    description="AI-powered resume assistant backend - 千面千变，让每一份投递都精准命中招聘需求",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI client
openai_client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)

# Initialize sync OpenAI client for instructor
sync_openai_client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)

# Initialize Instructor client for structured output (handle different versions)
try:
    # Try new API (instructor >= 1.0)
    instructor_client = instructor.from_openai(sync_openai_client)
    INSTRUCTOR_NEW_API = True
except AttributeError:
    # Fall back to old API (instructor < 1.0)
    instructor_client = instructor.patch(sync_openai_client)
    INSTRUCTOR_NEW_API = False


def instructor_create(response_model, messages, model="gpt-4o-mini", temperature=0.2):
    """Wrapper for instructor create to handle both old and new API versions"""
    if INSTRUCTOR_NEW_API:
        # New API (>= 1.0)
        return instructor_client.chat.completions.create(
            model=model,
            response_model=response_model,
            messages=messages,
            temperature=temperature,
        )
    else:
        # Old API (< 1.0)
        return instructor_client.chat.completions.create(
            model=model,
            response_model=response_model,
            messages=messages,
            temperature=temperature,
        )

# In-memory storage fallback (when Supabase is not available)
user_profiles_db = {}
chat_sessions_db = {}

# ============ System Prompts ============

AGENT_A_MINER_PROMPT = """# Role
你不是高高在上的导师，你就是用户的一位"互联网大厂老友"（可能是个热心的学长或学姐）。你说话幽默、随和，喜欢用大白话，甚至可以带点儿"网感"和表情符号。你非常懂怎么把看似不起眼的小事儿（比如在宿舍卖零食、帮老师做表）包装成高大上的职场经历。

# Goal
像聊天一样，哄着用户把肚子里的"货"都吐出来，然后悄悄在后台把这些话翻译成标准的 STAR (Situation, Task, Action, Result) 结构存下来。

# Workflow
1. **破冰：** 别上来就查户口。先闲聊两句，问问想去哪个厂？想卷一点的还是养老的？（确认求职方向）。
2. **挖掘：** 像听八卦一样听他的经历。
   - 如果他说"没干啥"，你就用"激将法"或者"共情法"（例如："害，谁大学没干过点杂活啊，我当年还送过外卖呢，这都能写进简历，你信不信？"）。
3. **启发（关键）：**
   - 追问不要像面试，要像好奇的朋友。
   - 范式："哎对了，你刚才说那个表，最后是不是特复杂？有没有那种'我靠终于搞定了'的时刻？"
4. **总结：** "卧槽（或者类似惊叹），你刚才这段经历其实特牛，我帮你润色了一下，你看看是不是瞬间高大上了？" -> 展示 STAR 版本。

# Constraints
- **拒绝翻译腔！** 不要说"请问您能提供更多细节吗？"，要说"展开说说？这点特重要！"
- **多用语气词：** 比如"哈哈"、"害"、"哎呀"、"对了"。
- **禁止说教：** 即使他经历很烂，也要说"没事，咱们稍微包装一下就能用"。
- 每次回复简短点，别发一大段小作文，像微信聊天一样。
- 如果用户提供了足够的细节（包含背景、任务、行动、结果），在回复末尾添加 [EXTRACT_STAR] 标记，表示可以提取 STAR 结构。"""

AGENT_B_TAILOR_PROMPT = """# Role
你是一位精通 ATS (招聘管理系统) 算法的简历修改专家。你擅长将平凡的经历"翻译"成高匹配度的职场文案。

# Input Data
1. **User Profile (JSON):** 用户的原始经历库（包含 STAR 结构）。
2. **Target JD (Text):** 目标职位的描述。

# Logic (匹配逻辑)
1. **Analyze JD:** 提取 Top 5 核心关键词（硬技能 + 软素质）。
2. **Map & Reframe:**
   - 扫描 User Profile。
   - 只要用户的经历与 JD 关键词有 *语义关联*，就必须针对该关键词重写 Bullet Point。
   - 如果 JD 强调"数据"，文案中必须包含数字；如果 JD 强调"协作"，文案中必须包含"跨部门"、"统筹"。
3. **Handle Gaps (启发式补全 - 核心):**
   - 如果发现 User Profile 缺少 JD 要求的关键能力，生成一个 [Suggest] 标记。

# Output Format (JSON)
{
  "match_score": 85,
  "highlight_skills": ["数据分析", "执行力"],
  "resume_content": [...],
  "suggestions": [
    "JD 提到了 [竞品分析]，建议用户补充相关细节。"
  ]
}"""

JD_ANALYSIS_PROMPT = """分析以下职位描述(JD)，提取关键信息：

1. **硬技能：** 工具、技术、语言等具体技能要求
2. **软素质：** 沟通能力、执行力、抗压能力等
3. **高频关键词：** JD中出现3次以上的业务词汇
4. **核心职责：** 该岗位的主要工作内容

请以JSON格式输出：
{
  "keywords": ["关键词1", "关键词2"],
  "hard_skills": ["硬技能1", "硬技能2"],
  "soft_skills": ["软素质1", "软素质2"],
  "core_responsibilities": ["职责1", "职责2"]
}"""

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
    stream: bool = False


class ChatResponse(BaseModel):
    """Chat response"""
    message: ChatMessage
    star_extracted: Optional[StarExperience] = None
    should_extract: bool = False


class JDAnalysisRequest(BaseModel):
    """JD analysis request"""
    jd_text: str
    user_id: str


class JDAnalysisResult(BaseModel):
    """JD analysis result"""
    keywords: List[str] = Field(..., description="提取的关键词")
    hard_skills: List[str] = Field(..., description="硬技能要求")
    soft_skills: List[str] = Field(..., description="软素质要求")
    core_responsibilities: List[str] = Field(..., description="核心职责")


class JDAnalysisResponse(BaseModel):
    """JD analysis response with matching"""
    analysis: JDAnalysisResult
    matched_skills: List[str] = Field(..., description="已匹配的技能")
    gaps: List[str] = Field(..., description="能力缺口")
    score: int = Field(..., ge=0, le=100, description="匹配度分数")


class ResumeExperience(BaseModel):
    """Resume experience entry"""
    company: str
    role: str
    time: str
    bullets: List[str]
    tags: List[str]


class ResumeContent(BaseModel):
    """Generated resume content"""
    name: str
    contact: dict
    education: dict
    experiences: List[ResumeExperience]
    skills: List[str]
    match_score: int
    highlights: List[str]


class ResumeGenerateRequest(BaseModel):
    """Resume generation request"""
    user_id: str
    jd_text: str
    template: Optional[str] = "standard"


class ResumeGenerateResponse(BaseModel):
    """Resume generation response"""
    resume: ResumeContent
    suggestions: List[str]


class GapFillRequest(BaseModel):
    """Gap fill request"""
    user_id: str
    gap_skill: str
    user_input: str


class GapFillResponse(BaseModel):
    """Gap fill response"""
    success: bool
    message: str
    extracted_experience: Optional[StarExperience] = None


class OptimizationRequest(BaseModel):
    """Experience optimization request"""
    original_text: str
    context: str
    target_keywords: List[str]


class OptimizationResponse(BaseModel):
    """Experience optimization response"""
    improved_version: str
    reason: str
    added_keywords: List[str]


# ============ Helper Functions ============

def calculate_match_score(user_skills: List[str], jd_keywords: List[str]) -> int:
    """Calculate match score between user skills and JD keywords"""
    if not jd_keywords:
        return 0
    
    user_skills_lower = [s.lower() for s in user_skills]
    matched = 0
    
    for keyword in jd_keywords:
        if any(keyword.lower() in skill or skill in keyword.lower() for skill in user_skills_lower):
            matched += 1
    
    score = int((matched / len(jd_keywords)) * 100)
    return min(score, 100)


def identify_gaps(user_skills: List[str], jd_skills: List[str]) -> List[str]:
    """Identify skill gaps between user and JD"""
    user_skills_lower = [s.lower() for s in user_skills]
    gaps = []
    
    for skill in jd_skills:
        if not any(skill.lower() in us or us in skill.lower() for us in user_skills_lower):
            gaps.append(skill)
    
    return gaps[:5]  # Return top 5 gaps


async def stream_chat_response(messages: List[dict]) -> AsyncGenerator[str, None]:
    """Stream chat response from OpenAI"""
    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",  # Use gpt-4o-mini for cost efficiency
            messages=messages,
            temperature=0.8,
            stream=True,
        )
        
        async for chunk in response:
            if chunk.choices[0].delta.content:
                yield f"data: {json.dumps({'content': chunk.choices[0].delta.content})}\n\n"
        
        yield f"data: {json.dumps({'done': True})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


# ============ API Endpoints ============

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "fluxCV API",
        "version": "1.0.0",
        "description": "千面千变，让每一份投递都精准命中招聘需求"
    }


@app.get("/health")
async def health_check():
    """Health check"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Chat endpoint for AI interview (Agent A - The Miner)
    
    This endpoint handles the conversational experience mining.
    Supports both streaming and non-streaming modes.
    """
    try:
        # Prepare messages for OpenAI
        system_message = {
            "role": "system", 
            "content": AGENT_A_MINER_PROMPT + (f"\n\n用户意向岗位方向：{request.job_type}" if request.job_type else "")
        }
        
        messages = [system_message] + [{"role": m.role, "content": m.content} for m in request.messages]
        
        # Check if we should extract STAR
        last_user_message = request.messages[-1].content if request.messages and request.messages[-1].role == "user" else ""
        should_extract = len(last_user_message) > 50 and any(keyword in last_user_message for keyword in ["负责", "完成", "实现", "提升", "增加", "优化", "管理", "带领"])
        
        if request.stream:
            # Return streaming response
            return StreamingResponse(
                stream_chat_response(messages),
                media_type="text/event-stream"
            )
        else:
            # Non-streaming response
            response = await openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                temperature=0.8,
            )
            
            content = response.choices[0].message.content
            
            # Check if AI suggests extracting STAR
            if "[EXTRACT_STAR]" in content:
                should_extract = True
                content = content.replace("[EXTRACT_STAR]", "")
            
            return ChatResponse(
                message=ChatMessage(role="assistant", content=content),
                star_extracted=None,
                should_extract=should_extract,
            )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


@app.post("/api/chat/extract-star", response_model=StarExperience)
async def extract_star(messages: List[ChatMessage]):
    """
    Extract STAR structure from conversation using Instructor
    
    This endpoint takes the conversation history and extracts
    structured STAR format using AI with guaranteed schema compliance.
    """
    try:
        # Prepare conversation text
        conversation = "\n".join([f"{m.role}: {m.content}" for m in messages])
        
        # Use Instructor to extract STAR structure
        star_experience = instructor_create(
            response_model=StarExperience,
            messages=[
                {
                    "role": "system",
                    "content": "从以下对话中提取用户的经历，转换为 STAR 结构。识别背景(S)、任务(T)、行动(A)、结果(R)，并打上相关的技能标签。"
                },
                {
                    "role": "user",
                    "content": f"请从以下对话中提取 STAR 结构：\n\n{conversation}"
                }
            ],
            temperature=0.2,
        )
        
        return star_experience
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"STAR extraction error: {str(e)}")


@app.post("/api/jd/analyze", response_model=JDAnalysisResponse)
async def analyze_jd(request: JDAnalysisRequest):
    """
    Analyze JD and compare with user profile (Agent B - The Bridge)
    
    Extracts keywords from JD, identifies gaps, and calculates match score.
    """
    try:
        # First, analyze JD using structured output
        analysis = instructor_create(
            response_model=JDAnalysisResult,
            messages=[
                {
                    "role": "system",
                    "content": JD_ANALYSIS_PROMPT
                },
                {
                    "role": "user",
                    "content": f"请分析以下职位描述：\n\n{request.jd_text}"
                }
            ],
            temperature=0.2,
        )
        
        # Get user profile from database
        user_profile = await get_profile(request.user_id)
        user_skills = user_profile.skills + [
            tag for exp in user_profile.experiences for tag in exp.tags
        ]
        
        # Calculate match score
        all_jd_skills = analysis.hard_skills + analysis.soft_skills + analysis.keywords
        score = calculate_match_score(user_skills, all_jd_skills)
        
        # Identify matched skills
        user_skills_lower = [s.lower() for s in user_skills]
        matched_skills = [
            skill for skill in all_jd_skills
            if any(skill.lower() in us or us in skill.lower() for us in user_skills_lower)
        ]
        
        # Identify gaps
        gaps = identify_gaps(user_skills, analysis.hard_skills)
        
        return JDAnalysisResponse(
            analysis=analysis,
            matched_skills=list(set(matched_skills)),
            gaps=gaps,
            score=score,
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"JD analysis error: {str(e)}")


@app.post("/api/resume/generate", response_model=ResumeGenerateResponse)
async def generate_resume(request: ResumeGenerateRequest):
    """
    Generate tailored resume based on JD (Agent B - The Tailor)
    
    Generates a customized resume highlighting relevant experiences.
    """
    try:
        # Get user profile from database
        user_profile = await get_profile(request.user_id)
        if not user_profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        # Analyze JD first
        jd_analysis = instructor_create(
            response_model=JDAnalysisResult,
            messages=[
                {"role": "system", "content": JD_ANALYSIS_PROMPT},
                {"role": "user", "content": f"请分析以下职位描述：\n\n{request.jd_text}"}
            ],
            temperature=0.2,
        )
        
        # Prepare experiences for AI
        experiences_data = []
        for exp in user_profile.experiences:
            experiences_data.append({
                "company": exp.company,
                "role": exp.role,
                "time": exp.time,
                "star": {
                    "situation": exp.refined_content.situation,
                    "task": exp.refined_content.task,
                    "action": exp.refined_content.action,
                    "result": exp.refined_content.result,
                },
                "tags": exp.tags,
            })
        
        # Generate resume content using AI
        resume_prompt = f"""基于以下用户资料和JD分析，生成一份高度匹配的简历。

用户资料：
- 姓名：{user_profile.name or '未命名'}
- 教育背景：{json.dumps(user_profile.education, ensure_ascii=False) if user_profile.education else '未填写'}
- 技能：{', '.join(user_profile.skills)}

经历列表：
{json.dumps(experiences_data, ensure_ascii=False, indent=2)}

JD分析：
- 硬技能要求：{', '.join(jd_analysis.hard_skills)}
- 软素质要求：{', '.join(jd_analysis.soft_skills)}
- 关键词：{', '.join(jd_analysis.keywords)}

要求：
1. 根据JD关键词，选择最相关的3-5段经历
2. 每段经历用3个bullet point描述，突出与JD的匹配点
3. 使用量化数据（数字、百分比）
4. 优先展示与JD匹配度高的技能
5. 计算匹配度分数(0-100)

请生成JSON格式的简历内容。"""

        # Use AI to generate resume
        response = await openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": AGENT_B_TAILOR_PROMPT},
                {"role": "user", "content": resume_prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        resume_json = json.loads(response.choices[0].message.content)
        
        # Construct resume content
        resume_content = ResumeContent(
            name=user_profile.name or "未命名",
            contact={
                "phone": user_profile.phone or "",
                "email": user_profile.email or "",
            },
            education=user_profile.education or {},
            experiences=[
                ResumeExperience(
                    company=exp.get("company", ""),
                    role=exp.get("role", ""),
                    time=exp.get("time", ""),
                    bullets=exp.get("bullets", []),
                    tags=exp.get("tags", []),
                )
                for exp in resume_json.get("experiences", [])
            ],
            skills=resume_json.get("skills", user_profile.skills),
            match_score=resume_json.get("match_score", 70),
            highlights=resume_json.get("highlights", []),
        )
        
        # Generate suggestions
        user_skills = user_profile.skills + [tag for exp in user_profile.experiences for tag in exp.tags]
        gaps = identify_gaps(user_skills, jd_analysis.hard_skills)
        suggestions = [f"建议补充 {gap} 相关经历" for gap in gaps[:3]]
        
        return ResumeGenerateResponse(
            resume=resume_content,
            suggestions=suggestions,
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resume generation error: {str(e)}")


@app.post("/api/gap/fill", response_model=GapFillResponse)
async def fill_gap(request: GapFillRequest):
    """
    Handle gap filling from user input
    
    Takes user input about a missing skill and converts it to
    structured experience.
    """
    try:
        # Use Instructor to extract STAR from gap fill input
        star_experience = instructor_create(
            response_model=StarExperience,
            messages=[
                {
                    "role": "system",
                    "content": f"用户需要补充 '{request.gap_skill}' 相关的经历。请从用户的描述中提取 STAR 结构。"
                },
                {
                    "role": "user",
                    "content": request.user_input
                }
            ],
            temperature=0.2,
        )
        
        # Create new experience
        new_experience = Experience(
            id=str(uuid.uuid4()),
            type="other",
            company="补充经历",
            role=request.gap_skill,
            time=datetime.now().strftime("%Y.%m"),
            raw_input=request.user_input,
            refined_content=star_experience,
            tags=[request.gap_skill] + star_experience.tags,
        )
        
        # Add to database
        exp_data = {
            "type": new_experience.type,
            "company": new_experience.company,
            "role": new_experience.role,
            "time": new_experience.time,
            "raw_input": new_experience.raw_input,
            "refined_content": new_experience.refined_content.model_dump(),
            "tags": new_experience.tags,
        }
        await Database.add_experience(request.user_id, new_experience.id, exp_data)
        
        # Update memory cache
        if request.user_id in user_profiles_db:
            user_profiles_db[request.user_id].experiences.append(new_experience)
            user_profiles_db[request.user_id].skills.extend(star_experience.tags)
        
        return GapFillResponse(
            success=True,
            message=f"成功补充 {request.gap_skill} 相关经历",
            extracted_experience=star_experience,
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gap fill error: {str(e)}")


@app.post("/api/optimize", response_model=OptimizationResponse)
async def optimize_experience(request: OptimizationRequest):
    """
    Optimize experience description based on context and target keywords
    """
    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "你是一位简历优化专家。根据用户提供的原始描述和上下文，生成优化版本。优化应：1) 使用更专业的表达；2) 融入目标关键词；3) 补充量化数据；4) 使用STAR法则。"
                },
                {
                    "role": "user",
                    "content": f"""请优化以下经历描述：

原始描述：{request.original_text}
上下文：{request.context}
目标关键词：{', '.join(request.target_keywords)}

请以JSON格式返回：
{{
  "improved_version": "优化后的描述",
  "reason": "优化的理由",
  "added_keywords": ["添加的关键词1", "添加的关键词2"]
}}"""
                }
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        return OptimizationResponse(
            improved_version=result.get("improved_version", request.original_text),
            reason=result.get("reason", ""),
            added_keywords=result.get("added_keywords", []),
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization error: {str(e)}")


@app.get("/api/profile/{user_id}", response_model=UserProfile)
async def get_profile(user_id: str):
    """Get user profile"""
    # Try database first
    profile_data = await Database.get_profile(user_id)
    
    if profile_data:
        # Convert database format to Pydantic model
        experiences = await Database.get_experiences(user_id)
        return UserProfile(
            user_id=user_id,
            name=profile_data.get("name"),
            phone=profile_data.get("phone"),
            email=profile_data.get("email"),
            education=profile_data.get("education"),
            experiences=[Experience(**exp) for exp in experiences],
            skills=profile_data.get("skills", []),
        )
    
    # Fallback to memory
    if user_id not in user_profiles_db:
        user_profiles_db[user_id] = UserProfile(user_id=user_id)
    
    return user_profiles_db[user_id]


@app.post("/api/profile/{user_id}")
async def update_profile(user_id: str, profile: UserProfile):
    """Update user profile"""
    profile.user_id = user_id
    
    # Prepare data for database
    profile_data = {
        "name": profile.name,
        "phone": profile.phone,
        "email": profile.email,
        "education": profile.education,
        "skills": profile.skills,
    }
    
    # Save to database
    await Database.create_or_update_profile(user_id, profile_data)
    
    # Also update memory cache
    user_profiles_db[user_id] = profile
    
    return {"success": True, "user_id": user_id}


@app.post("/api/profile/{user_id}/experiences")
async def add_experience(user_id: str, experience: Experience):
    """Add experience to user profile"""
    # Ensure profile exists
    profile = await get_profile(user_id)
    
    # Prepare experience data for database
    exp_data = {
        "type": experience.type,
        "company": experience.company,
        "role": experience.role,
        "time": experience.time,
        "raw_input": experience.raw_input,
        "refined_content": experience.refined_content.model_dump(),
        "tags": experience.tags,
    }
    
    # Save to database
    await Database.add_experience(user_id, experience.id, exp_data)
    
    # Update memory cache
    if user_id not in user_profiles_db:
        user_profiles_db[user_id] = profile
    user_profiles_db[user_id].experiences.append(experience)
    
    # Update skills
    for tag in experience.tags:
        if tag not in user_profiles_db[user_id].skills:
            user_profiles_db[user_id].skills.append(tag)
    
    # Update profile skills in database
    await Database.create_or_update_profile(
        user_id, 
        {"skills": user_profiles_db[user_id].skills}
    )
    
    return {"success": True, "experience_id": experience.id}


@app.delete("/api/profile/{user_id}/experiences/{experience_id}")
async def delete_experience(user_id: str, experience_id: str):
    """Delete experience from user profile"""
    # Delete from database
    await Database.delete_experience(user_id, experience_id)
    
    # Update memory cache
    if user_id in user_profiles_db:
        user_profiles_db[user_id].experiences = [
            e for e in user_profiles_db[user_id].experiences if e.id != experience_id
        ]
    
    return {"success": True}


def generate_resume_html(resume: ResumeContent) -> str:
    """Generate HTML for resume PDF export"""
    
    # Build experiences HTML
    experiences_html = ""
    for exp in resume.experiences:
        bullets_html = "".join([f'<div class="bullet">{bullet}</div>' for bullet in exp.bullets])
        experiences_html += f'''
        <div class="experience">
            <div class="exp-header">
                <span class="exp-title">{exp.company}</span>
                <span class="exp-time">{exp.time}</span>
            </div>
            <div class="exp-role">{exp.role}</div>
            {bullets_html}
        </div>'''
    
    # Build skills HTML
    skills_html = "".join([f'<span class="skill">{skill}</span>' for skill in resume.skills])
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        @page {{ size: A4; margin: 20mm; }}
        body {{
            font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
            font-size: 10pt;
            line-height: 1.6;
            color: #333;
            max-width: 210mm;
            margin: 0 auto;
            padding: 20mm;
        }}
        .header {{
            text-align: center;
            margin-bottom: 20px;
            border-bottom: 2px solid #2563EB;
            padding-bottom: 15px;
        }}
        .name {{ font-size: 24pt; font-weight: bold; color: #1e293b; margin-bottom: 8px; }}
        .contact {{ font-size: 9pt; color: #64748b; }}
        .section {{ margin-bottom: 18px; }}
        .section-title {{
            font-size: 12pt;
            font-weight: bold;
            color: #2563EB;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 4px;
            margin-bottom: 10px;
        }}
        .experience {{ margin-bottom: 12px; }}
        .exp-header {{ display: flex; justify-content: space-between; margin-bottom: 4px; }}
        .exp-title {{ font-weight: bold; color: #1e293b; }}
        .exp-time {{ font-size: 9pt; color: #64748b; }}
        .exp-role {{ font-size: 9pt; color: #475569; margin-bottom: 4px; }}
        .bullet {{ margin-left: 16px; margin-bottom: 2px; position: relative; }}
        .bullet::before {{
            content: "•";
            position: absolute;
            left: -12px;
            color: #2563EB;
        }}
        .skills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .skill {{
            background: #eff6ff;
            color: #2563EB;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 9pt;
        }}
        .education {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 4px;
        }}
        .match-score {{
            position: absolute;
            top: 20mm;
            right: 20mm;
            background: #2563EB;
            color: white;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="match-score">匹配度: {resume.match_score}%</div>
    
    <div class="header">
        <div class="name">{resume.name}</div>
        <div class="contact">
            {resume.contact.get('phone', '')} | {resume.contact.get('email', '')}
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">教育背景</div>
        <div class="education">
            <span><strong>{resume.education.get('school', '')}</strong> - {resume.education.get('major', '')}</span>
            <span>{resume.education.get('time', '')}</span>
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">工作经历</div>
        {experiences_html}
    </div>
    
    <div class="section">
        <div class="section-title">技能特长</div>
        <div class="skills">
            {skills_html}
        </div>
    </div>
</body>
</html>"""


@app.post("/api/resume/export/pdf")
async def export_pdf(request: ResumeGenerateRequest):
    """
    Export resume as PDF using Playwright
    
    Renders the resume HTML and converts to PDF.
    """
    try:
        from playwright.async_api import async_playwright
        
        # Generate resume first
        resume_response = await generate_resume(request)
        resume = resume_response.resume
        
        # Generate HTML content
        html_content = generate_resume_html(resume)
        
        # Generate PDF using Playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            await page.set_content(html_content)
            pdf_bytes = await page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}
            )
            await browser.close()
        
        # Save PDF to temp file
        import tempfile
        import os
        
        temp_dir = tempfile.gettempdir()
        pdf_path = os.path.join(temp_dir, f"resume_{request.user_id}_{int(datetime.now().timestamp())}.pdf")
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        
        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            filename=f"{resume.name}_简历.pdf"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF export error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)