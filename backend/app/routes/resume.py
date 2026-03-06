"""
Resume API Routes
Handles resume generation and export
"""

from fastapi import APIRouter, HTTPException
from typing import List
import json

from app.models import (
    ResumeGenerateRequest,
    ResumeGenerateResponse,
    ResumeContent,
    ResumeExperience,
    GapFillRequest,
    GapFillResponse,
    OptimizationRequest,
    OptimizationResponse,
    StarExperience,
    Experience,
)
from app.services import get_async_openai_client, create_instructor_response_async
from app.utils import get_logger, generate_uuid, get_timestamp
from app.config import settings

logger = get_logger(__name__)
router = APIRouter()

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


async def get_profile(user_id: str):
    """Get user profile - imported from profile routes"""
    from app.routes.profile import get_profile as _get_profile
    return await _get_profile(user_id)


def identify_gaps(user_skills: List[str], jd_skills: List[str]) -> List[str]:
    """Identify skill gaps between user and JD"""
    gaps = []
    user_skills_lower = [s.lower() for s in user_skills]
    
    for skill in jd_skills:
        if skill.lower() not in user_skills_lower:
            gaps.append(skill)
    
    return gaps[:5]


@router.post("/resume/generate", response_model=ResumeGenerateResponse)
async def generate_resume(request: ResumeGenerateRequest):
    """Generate tailored resume based on JD"""
    from app.routes.jd import JD_ANALYSIS_PROMPT
    from app.models import JDAnalysisResult
    
    try:
        user_profile = await get_profile(request.user_id)
        if not user_profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        jd_fallback = {
            "keywords": ["职位", "经验", "技能"],
            "hard_skills": ["沟通能力", "团队合作"],
            "soft_skills": ["责任心", "学习能力"],
            "core_responsibilities": ["完成日常工作", "协助团队"]
        }
        
        jd_analysis = await create_instructor_response_async(
            response_model=JDAnalysisResult,
            messages=[
                {"role": "system", "content": JD_ANALYSIS_PROMPT},
                {"role": "user", "content": f"请分析以下职位描述：\n\n{request.jd_text}"}
            ],
            temperature=0.2,
            fallback=jd_fallback
        )
        
        experiences_data = []
        for exp in user_profile.experiences:
            experiences_data.append({
                "company": exp.company,
                "role": exp.role,
                "time": exp.time,
                "star": {
                    "situation": exp.refined_content.situation if exp.refined_content else "",
                    "task": exp.refined_content.task if exp.refined_content else "",
                    "action": exp.refined_content.action if exp.refined_content else "",
                    "result": exp.refined_content.result if exp.refined_content else "",
                },
                "tags": exp.tags,
            })
        
        resume_prompt = f"""基于以下用户资料和JD分析，生成一份高度匹配的简历。

用户资料：
- 姓名：{user_profile.basic_info.name or '未命名'}
- 教育背景：{json.dumps([edu.model_dump() for edu in user_profile.education], ensure_ascii=False) if user_profile.education else '未填写'}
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
        
        try:
            client = get_async_openai_client()
            response = await client.chat.completions.create(
                model=settings.DEFAULT_MODEL,
                messages=[
                    {"role": "system", "content": AGENT_B_TAILOR_PROMPT},
                    {"role": "user", "content": resume_prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            resume_json = json.loads(response.choices[0].message.content)
        except Exception as e:
            logger.warning(f"AI resume generation failed, using fallback: {e}")
            resume_json = {
                "experiences": [
                    {
                        "company": exp.company,
                        "role": exp.role,
                        "time": exp.time,
                        "bullets": [
                            f"在{exp.company}担任{exp.role}",
                            exp.refined_content.action if exp.refined_content and exp.refined_content.action else "负责相关工作",
                            exp.refined_content.result if exp.refined_content and exp.refined_content.result else "取得良好成果"
                        ],
                        "tags": exp.tags if exp.tags else ["经验"]
                    }
                    for exp in user_profile.experiences[:5]
                ],
                "skills": user_profile.skills if user_profile.skills else ["沟通能力", "团队合作"],
                "match_score": 70,
                "highlights": ["具备相关工作经验", "良好的职业素养"]
            }
        
        resume_content = ResumeContent(
            name=user_profile.basic_info.name or "未命名",
            contact={
                "phone": user_profile.basic_info.phone or "",
                "email": user_profile.basic_info.email or "",
            },
            education=[edu.model_dump() for edu in user_profile.education] if user_profile.education else [],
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
        
        user_skills = user_profile.skills + [
            tag for exp in user_profile.experiences for tag in exp.tags
        ]
        gaps = identify_gaps(user_skills, jd_analysis.hard_skills)
        suggestions = [f"建议补充 {gap} 相关经历" for gap in gaps[:3]]
        
        return ResumeGenerateResponse(
            resume=resume_content,
            suggestions=suggestions,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Resume generation error: {e}")
        raise HTTPException(status_code=500, detail="简历生成失败，请稍后重试")


@router.post("/gap/fill", response_model=GapFillResponse)
async def fill_gap(request: GapFillRequest):
    """Handle gap filling from user input"""
    from app.database import Database
    from app.routes.profile import user_profiles_db
    
    try:
        star_experience = await create_instructor_response_async(
            response_model=StarExperience,
            messages=[
                {
                    "role": "system",
                    "content": f"用户需要补充 '{request.gap_skill}' 相关的经历。请从用户的描述中提取 STAR 结构。请以JSON格式输出，包含以下字段：situation, task, action, result, tags。"
                },
                {
                    "role": "user",
                    "content": request.user_input
                }
            ],
            temperature=0.2,
        )
        
        new_experience = Experience(
            id=generate_uuid(),
            type="other",
            company="补充经历",
            role=request.gap_skill,
            time=get_timestamp()[:7].replace("-", "."),
            raw_input=request.user_input,
            refined_content=star_experience,
            tags=[request.gap_skill] + star_experience.tags,
        )
        
        exp_data = {
            "type": new_experience.type,
            "company": new_experience.company,
            "role": new_experience.role,
            "time": new_experience.time,
            "raw_input": new_experience.raw_input,
            "refined_content": new_experience.refined_content.model_dump() if new_experience.refined_content else None,
            "tags": new_experience.tags,
        }
        await Database.add_experience(request.user_id, new_experience.id, exp_data)
        
        if request.user_id in user_profiles_db:
            user_profiles_db[request.user_id].experiences.append(new_experience)
            user_profiles_db[request.user_id].skills.extend(star_experience.tags)
        
        return GapFillResponse(
            success=True,
            message=f"成功补充 {request.gap_skill} 相关经历",
            extracted_experience=star_experience,
        )
    
    except Exception as e:
        logger.error(f"Gap fill error: {e}")
        raise HTTPException(status_code=500, detail="经历补充失败，请稍后重试")


@router.post("/optimize", response_model=OptimizationResponse)
async def optimize_experience(request: OptimizationRequest):
    """Optimize experience description"""
    try:
        client = get_async_openai_client()
        response = await client.chat.completions.create(
            model=settings.DEFAULT_MODEL,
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


class ResumeExportRequest:
    pass


@router.post("/resume/export/pdf")
async def export_resume_pdf(request: dict):
    """Export resume as PDF"""
    from fastapi.responses import Response
    
    try:
        user_id = request.get("user_id")
        jd_text = request.get("jd_text", "")
        template = request.get("template", "standard")
        
        user_profile = await get_profile(user_id)
        if not user_profile:
            raise HTTPException(status_code=404, detail="User profile not found")
        
        resume_markdown = f"""# {user_profile.basic_info.name or '未命名'}

**联系方式**: {user_profile.basic_info.phone or ''} | {user_profile.basic_info.email or ''}

## 教育背景
"""
        for edu in (user_profile.education or []):
            resume_markdown += f"- **{edu.school}** | {edu.major} | {edu.degree} | {edu.time}\n"
        
        resume_markdown += "\n## 工作经历\n"
        for exp in (user_profile.experiences or []):
            resume_markdown += f"\n### {exp.company} | {exp.role} | {exp.time}\n"
            if exp.refined_content:
                if exp.refined_content.situation:
                    resume_markdown += f"- **情境**: {exp.refined_content.situation}\n"
                if exp.refined_content.task:
                    resume_markdown += f"- **任务**: {exp.refined_content.task}\n"
                if exp.refined_content.action:
                    resume_markdown += f"- **行动**: {exp.refined_content.action}\n"
                if exp.refined_content.result:
                    resume_markdown += f"- **结果**: {exp.refined_content.result}\n"
        
        resume_markdown += "\n## 技能\n"
        for skill in (user_profile.skills or []):
            resume_markdown += f"- {skill}\n"
        
        resume_markdown += "\n## 荣誉奖项\n"
        for honor in (user_profile.honors or []):
            resume_markdown += f"- {honor}\n"
        
        return Response(
            content=resume_markdown.encode('utf-8'),
            media_type="text/markdown",
            headers={
                "Content-Disposition": f"attachment; filename=resume_{user_id}.md"
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"PDF export error: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.post("/resume/export")
async def export_resume(request: dict):
    """Export resume in various formats (markdown, docx, json)"""
    from fastapi.responses import Response
    
    try:
        user_id = request.get("user_id")
        format_type = request.get("format", "markdown")
        resume_content = request.get("resume_content", {})
        
        if format_type == "markdown" or format_type == "md":
            basic_info = resume_content.get("basic_info", {})
            resume_markdown = f"""# {basic_info.get('name', '未命名')}

**联系方式**: {basic_info.get('phone', '')} | {basic_info.get('email', '')}

## 教育背景
"""
            for edu in resume_content.get("education", []):
                resume_markdown += f"- **{edu.get('school', '')}** | {edu.get('major', '')} | {edu.get('degree', '')} | {edu.get('time', '')}\n"
            
            resume_markdown += "\n## 工作经历\n"
            for exp in resume_content.get("experiences", []):
                resume_markdown += f"\n### {exp.get('company', '')} | {exp.get('role', '')} | {exp.get('time', '')}\n"
                for bullet in exp.get("bullets", []):
                    resume_markdown += f"- {bullet}\n"
            
            resume_markdown += "\n## 技能\n"
            for skill in resume_content.get("skills", []):
                resume_markdown += f"- {skill}\n"
            
            resume_markdown += "\n## 荣誉奖项\n"
            for honor in resume_content.get("honors", []):
                resume_markdown += f"- {honor}\n"
            
            return Response(
                content=resume_markdown.encode('utf-8'),
                media_type="text/markdown",
                headers={
                    "Content-Disposition": f"attachment; filename=resume_{user_id}.md"
                }
            )
        
        elif format_type == "json":
            return Response(
                content=json.dumps(resume_content, ensure_ascii=False, indent=2).encode('utf-8'),
                media_type="application/json",
                headers={
                    "Content-Disposition": f"attachment; filename=resume_{user_id}.json"
                }
            )
        
        elif format_type == "docx":
            resume_markdown = f"# 简历导出\n\n"
            basic_info = resume_content.get("basic_info", {})
            resume_markdown += f"姓名: {basic_info.get('name', '未命名')}\n"
            resume_markdown += f"联系方式: {basic_info.get('phone', '')} | {basic_info.get('email', '')}\n\n"
            
            return Response(
                content=resume_markdown.encode('utf-8'),
                media_type="text/plain",
                headers={
                    "Content-Disposition": f"attachment; filename=resume_{user_id}.txt"
                }
            )
        
        else:
            raise HTTPException(status_code=400, detail=f"不支持的导出格式: {format_type}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Resume export error: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")
