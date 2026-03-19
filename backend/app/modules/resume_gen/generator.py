"""
Resume Generator
模块二：简历生成器
负责生成最终简历
"""

from typing import List, Tuple
from app.models import (
    UserProfile,
    ResumeContent,
    ResumeExperience,
    ResumeBasicInfo,
    JDAnalysisResult,
    Experience,
)


AGENT_B_TAILOR_PROMPT = """# Role
你是一位精通 ATS (招聘管理系统) 算法的简历修改专家。你擅长将平凡的经历"翻译"成高匹配度的职场文案。

# Input Data
1. **User Profile (JSON):** 用户的原始经历库（包含 STAR 结构）。
2. **Target JD (Text):** 目标职位的描述。
3. **Match Scores:** 每段经历与JD的匹配度分数和匹配关键词。

# Logic (匹配逻辑)
1. **Analyze JD:** 提取 Top 5 核心关键词（硬技能 + 软素质）。
2. **Map & Reframe:**
   - 扫描 User Profile，参考 match_score 选择最相关的经历。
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
}

# Bullet Point 写作规范
1. 每个bullet point必须包含：动词 + 具体行动 + 量化结果
2. 使用强动词开头：负责、主导、推动、优化、提升、降低、实现、设计、开发
3. 必须包含数字：用户数、转化率、增长率、处理量、节省成本等
4. 突出与JD关键词的对应关系"""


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
            # 1. 使用 EnhancedMatcher 智能筛选经历
            # 延迟导入避免循环依赖
            from app.modules.resume_gen.enhanced_matcher import EnhancedMatcher
            
            print(f"[INFO] Matching {len(profile.experiences)} experiences against JD...")
            scored_experiences = EnhancedMatcher.match_experiences(
                profile, jd_analysis, use_semantic=True, user_id=getattr(profile, 'user_id', '')
            )
            
            # 2. 选择匹配度最高的 top_k 条经历
            top_experiences = scored_experiences[:top_k]
            print(f"[INFO] Selected top {len(top_experiences)} experiences by match score")
            
            # 3. 构建带有匹配信息的经历数据
            experiences_data = []
            for exp, score in top_experiences:
                exp_data = {
                    "company": exp.company,
                    "role": exp.role,
                    "time": exp.time,
                    "star": {
                        "situation": exp.star.situation if exp.star else "",
                        "task": exp.star.task if exp.star else "",
                        "action": exp.star.action if exp.star else "",
                        "result": exp.star.result if exp.star else "",
                    },
                    "tags": exp.tags if exp.tags else [],
                    "match_score": round(score.weighted_score, 1),
                    "matched_keywords": score.matched_keywords,
                    "semantic_matches": score.semantic_matches,
                }
                experiences_data.append(exp_data)
                print(f"  - {exp.company} ({exp.role}): match_score={score.weighted_score:.1f}, keywords={score.matched_keywords}")

            # 4. 优化后的 Prompt
            resume_prompt = f"""你是一位专业的简历优化专家。请基于以下信息生成一份高度匹配的简历。

【用户基本信息】
- 姓名：{profile.basic_info.name or '未命名'}
- 教育背景：{json.dumps([edu.model_dump() for edu in profile.education], ensure_ascii=False) if profile.education else '未填写'}
- 技能：{', '.join(profile.skills) if profile.skills else '未填写'}

【目标职位要求】
- 核心硬技能：{', '.join(jd_analysis.hard_skills) if jd_analysis.hard_skills else '无'}
- 核心软技能：{', '.join(jd_analysis.soft_skills) if jd_analysis.soft_skills else '无'}
- 关键要求：{', '.join(jd_analysis.keywords[:10]) if jd_analysis.keywords else '无'}

【候选经历（已按匹配度排序）】
{json.dumps(experiences_data, ensure_ascii=False, indent=2)}

【生成要求】
1. 从候选经历中选择最相关的3-5段（参考match_score，优先选择分数高的）
2. 每段经历用3个高质量的bullet point描述
3. 每个bullet point必须：
   - 使用STAR法则（情境-任务-行动-结果）
   - 包含量化数据（数字、百分比、规模）
   - 突出与JD关键词的匹配（参考matched_keywords）
   - 使用专业、简洁的职场语言
4. 技能列表按JD要求的优先级排序（JD中提到的技能优先）
5. 计算整体匹配度分数(0-100)，基于经历与JD的匹配程度
6. 生成3-5个highlight_skills，突出核心优势

请生成JSON格式的简历内容，确保所有字段都正确填充。"""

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
            print(f"[INFO] Resume generated successfully with match_score: {resume_json.get('match_score', 'N/A')}")

        except Exception as e:
            print(f"[WARN] AI resume generation failed, using fallback: {e}")
            resume_json = ResumeGenerator._generate_fallback_resume(
                profile, jd_analysis, top_k
            )

        return ResumeContent(
            basic_info=ResumeBasicInfo(
                name=profile.basic_info.name or "未命名",
                phone=profile.basic_info.phone or "",
                email=profile.basic_info.email or "",
            ),
            education=profile.education,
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
            skills=resume_json.get("skills", ResumeGenerator._prioritize_skills(profile.skills, jd_analysis)),
            match_score=resume_json.get("match_score", 70),
            highlights=resume_json.get("highlights", []),
        )

    @staticmethod
    def _generate_fallback_resume(
        profile: UserProfile,
        jd_analysis: JDAnalysisResult,
        top_k: int = 5
    ) -> dict:
        """生成fallback简历（当AI调用失败时使用）"""
        import json
        
        print("[INFO] Generating fallback resume with EnhancedMatcher...")
        
        try:
            # 延迟导入避免循环依赖
            from app.modules.resume_gen.enhanced_matcher import EnhancedMatcher
            
            # 使用 EnhancedMatcher 进行基础匹配
            scored_experiences = EnhancedMatcher.match_experiences(
                profile, jd_analysis, use_semantic=False, user_id=getattr(profile, 'user_id', '')
            )
            
            experiences = []
            for exp, score in scored_experiences[:top_k]:
                bullets = ResumeGenerator._generate_fallback_bullets(exp, jd_analysis)
                experiences.append({
                    "company": exp.company,
                    "role": exp.role,
                    "time": exp.time,
                    "bullets": bullets,
                    "tags": exp.tags if exp.tags else ["经验"]
                })
        except Exception as e:
            print(f"[WARN] EnhancedMatcher failed, using basic fallback: {e}")
            # 最基本的fallback
            experiences = [
                {
                    "company": exp.company,
                    "role": exp.role,
                    "time": exp.time,
                    "bullets": [
                        f"在{exp.company}担任{exp.role}，负责核心业务模块",
                        exp.star.action if exp.star and exp.star.action else "参与项目开发与实施，确保按时交付",
                        exp.star.result if exp.star and exp.star.result else "获得团队认可，积累相关经验"
                    ],
                    "tags": exp.tags if exp.tags else ["经验"]
                }
                for exp in profile.experiences[:top_k]
            ]

        # 技能排序
        prioritized_skills = ResumeGenerator._prioritize_skills(profile.skills, jd_analysis)

        return {
            "experiences": experiences,
            "skills": prioritized_skills if prioritized_skills else ["沟通能力", "团队合作", "学习能力"],
            "match_score": 65,
            "highlights": ["具备相关工作经验", "良好的职业素养", "快速学习能力"]
        }

    @staticmethod
    def _generate_fallback_bullets(exp: Experience, jd_analysis: JDAnalysisResult) -> List[str]:
        """生成fallback bullet points"""
        bullets = []
        
        # 获取JD关键词用于匹配
        jd_keywords = set(
            (jd_analysis.hard_skills + jd_analysis.soft_skills + jd_analysis.keywords)
        ) if jd_analysis else set()
        
        # Bullet 1: 基础职责描述
        if exp.star and exp.star.action:
            action = exp.star.action
            # 尝试匹配JD关键词
            for keyword in jd_keywords:
                if keyword in action:
                    bullets.append(f"负责{action}，确保项目顺利推进")
                    break
            else:
                bullets.append(f"负责{action}，参与核心业务模块开发")
        else:
            bullets.append(f"在{exp.company}担任{exp.role}，负责相关业务模块")
        
        # Bullet 2: 具体行动
        if exp.star and exp.star.task:
            bullets.append(f"{exp.star.task}，协调资源确保目标达成")
        else:
            bullets.append(f"参与{exp.company}核心业务，与团队紧密协作")
        
        # Bullet 3: 结果
        if exp.star and exp.star.result:
            result = exp.star.result
            # 尝试提取数字
            import re
            numbers = re.findall(r'\d+', result)
            if numbers:
                bullets.append(f"{result}，获得团队和客户认可")
            else:
                bullets.append(f"{result}，积累相关领域经验")
        else:
            bullets.append(f"在{exp.role}岗位上积累丰富经验，具备良好职业素养")
        
        return bullets

    @staticmethod
    def _prioritize_skills(user_skills: List[str], jd_analysis: JDAnalysisResult) -> List[str]:
        """根据JD要求对技能进行优先级排序"""
        if not user_skills:
            return []
        
        if not jd_analysis:
            return user_skills
        
        # 构建JD技能集合
        jd_skills = set()
        for skill in (jd_analysis.hard_skills + jd_analysis.soft_skills + jd_analysis.keywords):
            jd_skills.add(skill.lower())
        
        # 匹配JD的技能排在前面
        matched = []
        unmatched = []
        
        for skill in user_skills:
            skill_lower = skill.lower()
            # 检查是否匹配JD技能（包含关系或相等）
            is_matched = any(
                skill_lower == jd_skill or skill_lower in jd_skill or jd_skill in skill_lower
                for jd_skill in jd_skills
            )
            if is_matched:
                matched.append(skill)
            else:
                unmatched.append(skill)
        
        return matched + unmatched
