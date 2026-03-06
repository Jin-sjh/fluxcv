"""
Resume Generator
模块二：简历生成器
负责生成最终简历
"""

from typing import List
from app.models import (
    UserProfile,
    ResumeContent,
    ResumeExperience,
    ResumeBasicInfo,
    JDAnalysisResult,
)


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
  "experiences": [
    {
      "company": "公司名",
      "role": "职位",
      "time": "时间",
      "bullets": ["bullet1", "bullet2", "bullet3"],
      "tags": ["标签1", "标签2"]
    }
  ],
  "skills": ["技能1", "技能2"],
  "suggestions": [
    "JD 提到了 [竞品分析]，建议用户补充相关细节。"
  ]
}"""


class ResumeGenerator:
    """简历生成器"""

    @staticmethod
    async def generate(
        profile: UserProfile,
        jd_text: str,
        jd_analysis: JDAnalysisResult,
        top_k: int = 5
    ) -> ResumeContent:
        """生成简历"""
        from app.services.llm_service import get_async_openai_client
        from app.config import settings
        import json

        print("[INFO] Generating resume...")

        try:
            experiences_data = []
            for exp in profile.experiences[:top_k]:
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
- 姓名：{profile.basic_info.name or '未命名'}
- 教育背景：{json.dumps([edu.model_dump() for edu in profile.education], ensure_ascii=False) if profile.education else '未填写'}
- 技能：{', '.join(profile.skills)}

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
            print(f"[WARN] AI resume generation failed, using fallback: {e}")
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
                    for exp in profile.experiences[:5]
                ],
                "skills": profile.skills if profile.skills else ["沟通能力", "团队合作"],
                "match_score": 70,
                "highlights": ["具备相关工作经验", "良好的职业素养"]
            }

        return ResumeContent(
            name=profile.basic_info.name or "未命名",
            contact={
                "phone": profile.basic_info.phone or "",
                "email": profile.basic_info.email or "",
            },
            education=[edu.model_dump() for edu in profile.education],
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
            skills=resume_json.get("skills", profile.skills),
            match_score=resume_json.get("match_score", 70),
            highlights=resume_json.get("highlights", []),
        )
