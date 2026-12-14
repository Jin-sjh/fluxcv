"""
LLM 输出的校验：丢弃并告警，不修补。

LLM 只能在候选里选：别名不存在、重复、缺理由的项一律丢弃，并在
warnings 里说明。列表里的一个坏项不会让整个响应失败。
"""

from typing import Any, List, Tuple

from pydantic import TypeAdapter, ValidationError

from app.exceptions import ResumeSelectionException
from app.models import LLMProjectPick, SelectionRequirement, SelectionWarning
from app.modules.resume_selection.candidates import CandidateProject, CandidateSet

MAX_REQUIREMENTS = 12
REQUIREMENT_MAX_CHARS = 200
REASON_MAX_CHARS = 300

_PROJECT_PICK = TypeAdapter(LLMProjectPick)


def warn(code: str, message: str) -> SelectionWarning:
    return SelectionWarning(code=code, message=message)


def clip_reason(reason: str) -> str:
    return reason.strip()[:REASON_MAX_CHARS]


def clean_requirements(raw: List[Any]) -> Tuple[List[SelectionRequirement], List[SelectionWarning]]:
    """去空白、去空条目、按去空白后全等去重、单条最多 200 字符、最多 12 条，再编号 R1…"""
    warnings: List[SelectionWarning] = []
    texts: List[str] = []
    seen = set()
    for item in raw:
        if not isinstance(item, str):
            warnings.append(warn("MALFORMED_ITEM", f"JD 要求里有一项不是文字：{type(item).__name__}"))
            continue
        text = item.strip()
        if not text or text in seen:
            continue
        seen.add(text)
        texts.append(text[:REQUIREMENT_MAX_CHARS])
    if len(texts) > MAX_REQUIREMENTS:
        warnings.append(warn("REQUIREMENTS_TRUNCATED",
                             f"JD 要求有 {len(texts)} 条，只保留前 {MAX_REQUIREMENTS} 条"))
        texts = texts[:MAX_REQUIREMENTS]
    if not texts:
        raise ResumeSelectionException(
            message="The LLM returned no usable JD requirements",
            code="LLM_FAILED", status_code=502, details={"reason": "invalid_output"},
        )
    return [SelectionRequirement(id=f"R{i}", text=text) for i, text in enumerate(texts, 1)], warnings


def validate_projects(raw: List[Any], candidates: CandidateSet) -> Tuple[List[Tuple[CandidateProject, str]], List[SelectionWarning]]:
    """第一层：只接受候选里的项目别名，必须带理由。结果按候选顺序（模板顺序、时间倒序）排列，不采用 LLM 的顺序。"""
    warnings: List[SelectionWarning] = []
    picked = {}
    for item in raw:
        try:
            pick = _PROJECT_PICK.validate_python(item)
        except ValidationError:
            warnings.append(warn("MALFORMED_ITEM", "第一层有一项格式不对（缺少项目别名或理由），已丢弃"))
            continue
        reason = clip_reason(pick.reason)
        if not reason:
            warnings.append(warn("MALFORMED_ITEM", f"第一层的 {pick.project} 没有给出理由，已丢弃"))
            continue
        project = candidates.by_alias(pick.project)
        if project is None:
            warnings.append(warn("UNKNOWN_PROJECT", f"第一层选了不存在的项目 {pick.project}，已丢弃"))
            continue
        if project.alias in picked:
            warnings.append(warn("DUPLICATE_PROJECT", f"第一层重复选了项目 {project.alias}，保留第一次"))
            continue
        picked[project.alias] = (project, reason)
    ordered = [picked[p.alias] for p in candidates.projects if p.alias in picked]
    return ordered, warnings
