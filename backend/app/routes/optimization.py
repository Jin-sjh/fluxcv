"""
Optimization API Routes
Handles resume optimization workflow
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid
import json

from app.services import get_async_openai_client
from app.config import settings
from app.utils import get_logger

logger = get_logger(__name__)
router = APIRouter()

# 内存存储（生产环境应使用数据库）
optimization_sessions = {}

class OptimizationStartRequest(BaseModel):
    user_id: str
    jd_text: str

class OptimizationChatRequest(BaseModel):
    session_id: str
    suggestion_id: str
    user_input: str

class GenerateOptimizedResumeRequest(BaseModel):
    session_id: str

# 新增：简历评价相关模型
class ResumeBasicInfo(BaseModel):
    name: str
    phone: str
    email: str

class ResumeExperience(BaseModel):
    type: Optional[str] = None
    company: str
    role: str
    time: str
    description: Optional[str] = None
    bullets: List[str] = []

class ResumeContent(BaseModel):
    basic_info: Optional[ResumeBasicInfo] = None
    education: List[Dict[str, Any]] = []
    experiences: List[ResumeExperience] = []
    honors: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    generated_at: Optional[str] = None

class ResumeEvaluateRequest(BaseModel):
    user_id: str
    jd_text: str
    resume_content: ResumeContent

class ResumeEvaluationDimensions(BaseModel):
    jd_match: int
    content_quality: int
    skill_coverage: int
    format_score: int
    experience_depth: int

class OptimizationTask(BaseModel):
    id: str
    category: str
    priority: str
    issue: str
    suggestion: str
    example: Optional[str] = None
    target_section: Optional[str] = None
    related_jd_keywords: Optional[List[str]] = None
    status: str = "pending"
    user_input: Optional[str] = None
    ai_response: Optional[str] = None
    completed_at: Optional[str] = None

class ResumeEvaluation(BaseModel):
    overall_score: int
    dimensions: ResumeEvaluationDimensions
    summary: str
    suggestions: List[OptimizationTask]
    evaluated_at: str

class ResumeEvaluateResponse(BaseModel):
    success: bool
    evaluation: ResumeEvaluation
    error: Optional[str] = None

# 新增：优化会话相关模型
class CreateOptimizationSessionRequest(BaseModel):
    user_id: str
    jd_text: str
    resume_content: ResumeContent
    evaluation: ResumeEvaluation

class ChatMessageExtended(BaseModel):
    id: str
    role: str
    content: str
    timestamp: str
    task_id: Optional[str] = None
    is_task_transition: Optional[bool] = None

class ResumeOptimizationSession(BaseModel):
    session_id: str
    user_id: str
    resume_version: str
    jd_text: str
    evaluation: ResumeEvaluation
    tasks: List[OptimizationTask]
    current_task_index: int
    messages: List[ChatMessageExtended]
    summary: Optional[str] = None
    optimization_plan: Optional[str] = None
    is_completed: bool = False
    created_at: str
    updated_at: str

class CreateOptimizationSessionResponse(BaseModel):
    success: bool
    session: ResumeOptimizationSession
    error: Optional[str] = None

class SendOptimizationMessageRequest(BaseModel):
    session_id: str
    user_message: str
    current_task_id: Optional[str] = None

class SendOptimizationMessageResponse(BaseModel):
    success: bool
    message: Optional[ChatMessageExtended] = None
    updated_task: Optional[OptimizationTask] = None
    next_task: Optional[OptimizationTask] = None
    is_all_completed: bool = False
    error: Optional[str] = None

class CompleteOptimizationSessionRequest(BaseModel):
    session_id: str
    user_confirm: bool

class CompleteOptimizationSessionResponse(BaseModel):
    success: bool
    summary: str
    optimization_plan: str
    optimized_resume: Optional[ResumeContent] = None
    improvements: List[str] = []
    error: Optional[str] = None

@router.post("/optimization/start")
async def start_optimization(request: OptimizationStartRequest):
    """Start optimization session"""
    return {
        "success": True,
        "session_id": "session_123",
        "suggestions": []
    }

@router.post("/optimization/chat")
async def optimization_chat(request: OptimizationChatRequest):
    """Chat during optimization"""
    return {
        "success": True,
        "message": "Chat response",
        "collected_info": {}
    }

@router.post("/optimization/generate")
async def generate_optimized_resume(request: GenerateOptimizedResumeRequest):
    """Generate optimized resume"""
    return {
        "success": True,
        "optimized_resume": {}
    }

@router.get("/optimization/{session_id}")
async def get_optimization_session(session_id: str):
    """Get optimization session"""
    return {
        "success": True,
        "session": {
            "session_id": session_id,
            "suggestions": []
        }
    }


# ============================================
# 新增：简历评价与优化任务API
# ============================================

EVALUATION_SYSTEM_PROMPT = """你是一位专业的简历评估专家。你需要根据JD要求，对简历进行全面评估，并给出具体的优化建议。

请以JSON格式返回评估结果，格式如下：
{
  "overall_score": 75,
  "dimensions": {
    "jd_match": 70,
    "content_quality": 75,
    "skill_coverage": 80,
    "format_score": 85,
    "experience_depth": 65
  },
  "summary": "简历整体评估总结...",
  "suggestions": [
    {
      "category": "quantification",
      "priority": "high",
      "issue": "具体问题描述",
      "suggestion": "具体优化建议",
      "example": "优化示例",
      "target_section": "目标章节"
    }
  ]
}

评分标准：
- jd_match (0-100): 简历内容与JD的匹配程度
- content_quality (0-100): 内容质量，包括表达、逻辑、专业性
- skill_coverage (0-100): 技能覆盖度，是否展示JD要求的技能
- format_score (0-100): 格式规范性
- experience_depth (0-100): 经历深度和具体性

建议类别包括：
- quantification: 数据量化问题
- star_method: STAR法则应用
- skills: 技能展示
- keywords: 关键词匹配
- experience: 经历描述
- format: 格式规范

优先级：high, medium, low

请确保返回有效的JSON格式。"""

@router.post("/resume/evaluate", response_model=ResumeEvaluateResponse)
async def evaluate_resume(request: ResumeEvaluateRequest):
    """
    评价简历质量
    基于JD和生成的简历内容，给出多维度评分和优化建议
    """
    try:
        resume = request.resume_content
        
        resume_json = {
            "basic_info": resume.basic_info.model_dump() if resume.basic_info else {},
            "education": resume.education,
            "experiences": [
                {
                    "company": exp.company,
                    "role": exp.role,
                    "time": exp.time,
                    "description": exp.description,
                    "bullets": exp.bullets
                }
                for exp in resume.experiences
            ],
            "honors": resume.honors or [],
            "skills": resume.skills or []
        }
        
        user_prompt = f"""请评估以下简历与JD的匹配度：

## 目标JD：
{request.jd_text}

## 简历内容：
{json.dumps(resume_json, ensure_ascii=False, indent=2)}

请给出详细的评估和优化建议。请务必以JSON格式返回结果。"""
        
        client = get_async_openai_client()
        response = await client.chat.completions.create(
            model=settings.DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": EVALUATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
        )
        
        content = response.choices[0].message.content
        logger.info(f"AI评估原始结果: {content[:500] if content else 'None'}...")
        
        if not content:
            raise ValueError("AI返回空内容")
        
        from app.services.llm_service import extract_json_from_content
        extracted_json = extract_json_from_content(content)
        result = json.loads(extracted_json)
        
        suggestions = []
        for i, s in enumerate(result.get("suggestions", [])):
            suggestions.append(OptimizationTask(
                id=str(uuid.uuid4()),
                category=s.get("category", "general"),
                priority=s.get("priority", "medium"),
                issue=s.get("issue", ""),
                suggestion=s.get("suggestion", ""),
                example=s.get("example"),
                target_section=s.get("target_section"),
                related_jd_keywords=s.get("related_jd_keywords"),
                status="pending"
            ))
        
        dimensions_data = result.get("dimensions", {})
        evaluation = ResumeEvaluation(
            overall_score=result.get("overall_score", 70),
            dimensions=ResumeEvaluationDimensions(
                jd_match=dimensions_data.get("jd_match", 70),
                content_quality=dimensions_data.get("content_quality", 70),
                skill_coverage=dimensions_data.get("skill_coverage", 70),
                format_score=dimensions_data.get("format_score", 70),
                experience_depth=dimensions_data.get("experience_depth", 70)
            ),
            summary=result.get("summary", "简历评估完成"),
            suggestions=suggestions,
            evaluated_at=datetime.now().isoformat()
        )
        
        return ResumeEvaluateResponse(
            success=True,
            evaluation=evaluation
        )
        
    except Exception as e:
        logger.error(f"简历评估失败: {e}", exc_info=True)
        default_evaluation = ResumeEvaluation(
            overall_score=70,
            dimensions=ResumeEvaluationDimensions(
                jd_match=70,
                content_quality=70,
                skill_coverage=70,
                format_score=70,
                experience_depth=70
            ),
            summary=f"评估过程中出现错误: {str(e)}",
            suggestions=[],
            evaluated_at=datetime.now().isoformat()
        )
        return ResumeEvaluateResponse(
            success=False,
            evaluation=default_evaluation,
            error=str(e)
        )


@router.post("/optimization/session/create", response_model=CreateOptimizationSessionResponse)
async def create_optimization_session(request: CreateOptimizationSessionRequest):
    """
    创建简历优化会话
    初始化优化任务列表和对话会话
    """
    try:
        session_id = f"session_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()
        
        # 初始化任务状态
        tasks = []
        for task in request.evaluation.suggestions:
            task.status = "pending"
            tasks.append(task)
        
        # 如果有任务，将第一个设为进行中
        if tasks:
            tasks[0].status = "in_progress"
        
        session = ResumeOptimizationSession(
            session_id=session_id,
            user_id=request.user_id,
            resume_version="v1",
            jd_text=request.jd_text,
            evaluation=request.evaluation,
            tasks=tasks,
            current_task_index=0,
            messages=[
                ChatMessageExtended(
                    id=str(uuid.uuid4()),
                    role="assistant",
                    content=f"👋 你好！我是你的简历优化助手。\n\n我发现了 **{len(tasks)} 个可以优化的地方**，让我们逐个解决，让你的简历更出色！\n\n我们从第一个建议开始：",
                    timestamp=now,
                    is_task_transition=True
                )
            ],
            is_completed=False,
            created_at=now,
            updated_at=now
        )
        
        # 添加第一个任务的详细说明
        if tasks:
            first_task = tasks[0]
            task_detail = f"\n\n**【建议 1/{len(tasks)}】**\n\n🔍 **问题：** {first_task.issue}\n\n💡 **建议：** {first_task.suggestion}"
            if first_task.example:
                task_detail += f"\n\n📝 **示例：** {first_task.example}"
            task_detail += "\n\n请告诉我你的想法或补充相关信息："
            
            session.messages.append(
                ChatMessageExtended(
                    id=str(uuid.uuid4()),
                    role="assistant",
                    content=task_detail,
                    timestamp=now,
                    task_id=first_task.id
                )
            )
        
        # 保存会话
        optimization_sessions[session_id] = session
        
        return CreateOptimizationSessionResponse(
            success=True,
            session=session
        )
        
    except Exception as e:
        return CreateOptimizationSessionResponse(
            success=False,
            session=None,
            error=str(e)
        )


OPTIMIZATION_CHAT_SYSTEM_PROMPT = """你是一位专业的简历优化顾问。你正在帮助用户逐个解决简历中的问题。

你的任务：
1. 理解用户提供的补充信息
2. 基于用户信息，生成优化后的简历内容片段
3. 解释优化的理由和效果

回复格式要求：
- 使用清晰的结构化文本
- 包含"优化后内容"部分，展示改进后的描述
- 包含"优化说明"部分，解释改进点
- 保持专业、友好的语气

如果用户的信息不够具体，可以追问更多细节。
如果用户表示不想修改某个问题，尊重用户选择，提示可以跳过。"""

@router.post("/optimization/session/message", response_model=SendOptimizationMessageResponse)
async def send_optimization_message(request: SendOptimizationMessageRequest):
    """
    发送优化对话消息
    在优化会话中发送消息，解决当前优化任务
    """
    try:
        session = optimization_sessions.get(request.session_id)
        if not session:
            return SendOptimizationMessageResponse(
                success=False,
                error="会话不存在"
            )
        
        now = datetime.now().isoformat()
        
        user_message = ChatMessageExtended(
            id=str(uuid.uuid4()),
            role="user",
            content=request.user_message,
            timestamp=now,
            task_id=request.current_task_id
        )
        session.messages.append(user_message)
        
        current_task = None
        if session.current_task_index < len(session.tasks):
            current_task = session.tasks[session.current_task_index]
        
        updated_task = None
        next_task = None
        is_all_completed = False
        
        if current_task and current_task.id == request.current_task_id:
            chat_history = "\n".join([
                f"{'用户' if m.role == 'user' else '助手'}: {m.content}"
                for m in session.messages[-6:]
            ])
            
            optimization_prompt = f"""你正在帮助用户优化简历。

## 目标JD：
{session.jd_text}

## 当前优化任务：
- 问题类别: {current_task.category}
- 问题描述: {current_task.issue}
- 优化建议: {current_task.suggestion}
- 示例: {current_task.example or '无'}

## 用户最新回复：
{request.user_message}

## 对话历史：
{chat_history}

请根据用户提供的补充信息，生成优化后的内容，并解释优化效果。如果用户表示不需要修改或想跳过，请确认并提示可以继续下一个任务。"""
            
            client = get_async_openai_client()
            ai_response = await client.chat.completions.create(
                model=settings.DEFAULT_MODEL,
                messages=[
                    {"role": "system", "content": OPTIMIZATION_CHAT_SYSTEM_PROMPT},
                    {"role": "user", "content": optimization_prompt}
                ],
                temperature=0.5
            )
            
            ai_content = ai_response.choices[0].message.content
            logger.info(f"AI优化回复: {ai_content[:300]}...")
            
            if "跳过" in request.user_message or "不需要" in request.user_message or "没有" in request.user_message:
                current_task.status = "skipped"
            else:
                current_task.status = "completed"
                current_task.ai_response = ai_content
            
            current_task.user_input = request.user_message
            current_task.completed_at = now
            updated_task = current_task
            
            session.current_task_index += 1
            
            if session.current_task_index < len(session.tasks):
                next_task = session.tasks[session.current_task_index]
                next_task.status = "in_progress"
                
                ai_content += f"""

---

接下来是 **【建议 {session.current_task_index + 1}/{len(session.tasks)}】**：

🔍 **问题：** {next_task.issue}

💡 **建议：** {next_task.suggestion}"""
                if next_task.example:
                    ai_content += f"\n\n📝 **示例：** {next_task.example}"
                ai_content += "\n\n请告诉我你的想法或补充相关信息："
            else:
                is_all_completed = True
                ai_content += """

---

🎉 **太棒了！所有优化建议都已处理完成。**

在生成最终优化方案之前，我想再确认一下：**还有你想补充的内容吗？**

如果有其他想调整的地方，请告诉我；如果没有，请回复"没有了"，我将为你生成完整的优化方案和优化后的简历。"""
        else:
            ai_content = "谢谢你的补充！我会将这些信息整合到简历中。"
        
        ai_message = ChatMessageExtended(
            id=str(uuid.uuid4()),
            role="assistant",
            content=ai_content,
            timestamp=now,
            task_id=next_task.id if next_task else None,
            is_task_transition=bool(next_task) or is_all_completed
        )
        session.messages.append(ai_message)
        session.updated_at = now
        
        return SendOptimizationMessageResponse(
            success=True,
            message=ai_message,
            updated_task=updated_task,
            next_task=next_task,
            is_all_completed=is_all_completed
        )
        
    except Exception as e:
        logger.error(f"发送优化消息失败: {e}")
        return SendOptimizationMessageResponse(
            success=False,
            error=str(e)
        )


COMPLETE_SESSION_SYSTEM_PROMPT = """你是一位专业的简历优化专家。你需要根据用户的优化对话记录，生成最终的优化简历。

请以JSON格式返回优化后的简历，格式如下：
{
  "summary": "优化总结...",
  "optimization_plan": "详细优化方案...",
  "improvements": ["改进点1", "改进点2", ...],
  "optimized_resume": {
    "basic_info": {"name": "", "phone": "", "email": ""},
    "education": [],
    "experiences": [
      {
        "company": "",
        "role": "",
        "time": "",
        "description": "",
        "bullets": []
      }
    ],
    "honors": [],
    "skills": []
  }
}

请确保返回有效的JSON格式。"""

@router.post("/optimization/session/complete", response_model=CompleteOptimizationSessionResponse)
async def complete_optimization_session(request: CompleteOptimizationSessionRequest):
    """
    完成优化会话
    所有任务完成后，生成优化方案和优化后的简历
    """
    try:
        session = optimization_sessions.get(request.session_id)
        if not session:
            return CompleteOptimizationSessionResponse(
                success=False,
                summary="",
                optimization_plan="",
                error="会话不存在"
            )
        
        completed_tasks = [t for t in session.tasks if t.status == "completed"]
        skipped_tasks = [t for t in session.tasks if t.status == "skipped"]
        
        task_summaries = []
        for task in completed_tasks:
            task_summaries.append(f"""
- 问题: {task.issue}
- 用户输入: {task.user_input}
- AI建议: {task.ai_response[:200] if task.ai_response else '无'}...""")
        
        complete_prompt = f"""请根据以下优化对话记录，生成最终的优化简历：

## 目标JD：
{session.jd_text}

## 原始简历评分：
- 总分: {session.evaluation.overall_score}
- JD匹配度: {session.evaluation.dimensions.jd_match}
- 内容质量: {session.evaluation.dimensions.content_quality}
- 技能覆盖: {session.evaluation.dimensions.skill_coverage}

## 已完成的优化任务：
{chr(10).join(task_summaries)}

## 原始简历内容：
{json.dumps(session.evaluation.model_dump(), ensure_ascii=False, indent=2)}

请生成优化后的完整简历，包含所有改进。"""
        
        client = get_async_openai_client()
        response = await client.chat.completions.create(
            model=settings.DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": COMPLETE_SESSION_SYSTEM_PROMPT},
                {"role": "user", "content": complete_prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        content = response.choices[0].message.content
        logger.info(f"AI完成会话结果: {content[:500]}...")
        
        result = json.loads(content)
        
        optimized_resume = None
        if "optimized_resume" in result:
            resume_data = result["optimized_resume"]
            optimized_resume = ResumeContent(
                basic_info=ResumeBasicInfo(**resume_data.get("basic_info", {})) if resume_data.get("basic_info") else None,
                education=resume_data.get("education", []),
                experiences=[
                    ResumeExperience(**exp) for exp in resume_data.get("experiences", [])
                ],
                honors=resume_data.get("honors"),
                skills=resume_data.get("skills")
            )
        
        session.is_completed = True
        session.summary = result.get("summary", "")
        session.optimization_plan = result.get("optimization_plan", "")
        session.updated_at = datetime.now().isoformat()
        
        return CompleteOptimizationSessionResponse(
            success=True,
            summary=result.get("summary", f"成功完成了 {len(completed_tasks)}/{len(session.tasks)} 个优化任务"),
            optimization_plan=result.get("optimization_plan", ""),
            optimized_resume=optimized_resume,
            improvements=result.get("improvements", [])
        )
        
    except Exception as e:
        logger.error(f"完成优化会话失败: {e}")
        return CompleteOptimizationSessionResponse(
            success=False,
            summary="",
            optimization_plan="",
            error=str(e)
        )


class SkipOptimizationTaskRequest(BaseModel):
    task_id: str


@router.post("/optimization/session/{session_id}/skip")
async def skip_optimization_task(session_id: str, request: SkipOptimizationTaskRequest):
    """
    跳过当前优化任务
    """
    try:
        session = optimization_sessions.get(session_id)
        if not session:
            return {"success": False, "error": "会话不存在"}

        # 找到并跳过当前任务
        current_task = None
        for task in session.tasks:
            if task.id == request.task_id:
                task.status = "skipped"
                current_task = task
                break

        if not current_task:
            return {"success": False, "error": "任务不存在"}

        # 移动到下一个任务
        session.current_task_index += 1
        next_task = None

        if session.current_task_index < len(session.tasks):
            next_task = session.tasks[session.current_task_index]
            next_task.status = "in_progress"

        session.updated_at = datetime.now().isoformat()

        return {
            "success": True,
            "next_task": {"id": next_task.id, "issue": next_task.issue} if next_task else None
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/optimization/session/{session_id}")
async def get_resume_optimization_session(session_id: str):
    """
    获取优化会话状态
    """
    session = optimization_sessions.get(session_id)
    if not session:
        return {"success": False, "error": "会话不存在"}
    
    return {"success": True, "session": session}
