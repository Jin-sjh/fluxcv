"""
JD Parser
模块二：JD 解析引擎
负责解析职位描述，提取关键信息
"""

from typing import List
from app.models import JDAnalysisResult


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


class JDParser:
    """JD 解析引擎"""

    @staticmethod
    def parse(jd_text: str) -> JDAnalysisResult:
        """解析 JD 文本 (同步版本)"""
        from app.services.llm_service import create_instructor_response
        
        print("[INFO] Parsing JD...")
        
        return create_instructor_response(
            response_model=JDAnalysisResult,
            messages=[
                {"role": "system", "content": JD_ANALYSIS_PROMPT},
                {"role": "user", "content": f"请分析以下职位描述：\n\n{jd_text}"}
            ],
            temperature=0.2,
        )

    @staticmethod
    async def parse_async(jd_text: str) -> JDAnalysisResult:
        """解析 JD 文本 (异步版本)"""
        from app.services.llm_service import create_instructor_response_async
        
        print("[INFO] Parsing JD (async)...")
        
        return await create_instructor_response_async(
            response_model=JDAnalysisResult,
            messages=[
                {"role": "system", "content": JD_ANALYSIS_PROMPT},
                {"role": "user", "content": f"请分析以下职位描述：\n\n{jd_text}"}
            ],
            temperature=0.2,
        )

    @staticmethod
    def extract_keywords(analysis: JDAnalysisResult) -> List[str]:
        """提取所有关键词（去重）"""
        all_keywords = set()
        all_keywords.update(analysis.keywords)
        all_keywords.update(analysis.hard_skills)
        all_keywords.update(analysis.soft_skills)
        return list(all_keywords)
