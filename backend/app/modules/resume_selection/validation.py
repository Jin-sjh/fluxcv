"""
LLM 输出的校验：丢弃并告警，不修补。

LLM 只能在候选里选：别名不存在、重复、缺理由的项一律丢弃，并在
warnings 里说明。列表里的一个坏项不会让整个响应失败。
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from pydantic import TypeAdapter, ValidationError

from app.exceptions import ResumeSelectionException
from app.models import (
    LLMPointPick,
    LLMProjectPick,
    LLMProjectPoints,
    ResumeSelection,
    SelectedAlternative,
    SelectedPoint,
    SelectedProject,
    SelectedProjectEntry,
    SelectionModule,
    SelectionRequirement,
    SelectionWarning,
)
from app.modules.resume_selection.candidates import CandidateProject, CandidateSet, PointRef

MAX_REQUIREMENTS = 12
REQUIREMENT_MAX_CHARS = 200
REASON_MAX_CHARS = 300

_PROJECT_PICK = TypeAdapter(LLMProjectPick)


WARNING_MAX_CHARS = 200  # 告警里会回显 LLM 给的别名和编号，限长避免响应被撑大


def warn(code: str, message: str) -> SelectionWarning:
    return SelectionWarning(code=code, message=message[:WARNING_MAX_CHARS])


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


# ---------------------------------------------------------------- 第二层

_PROJECT_POINTS = TypeAdapter(LLMProjectPoints)
_POINT_PICK = TypeAdapter(LLMPointPick)


@dataclass
class KeptPoint:
    ref: PointRef
    reason: str
    matched: List[str]
    expression_id: Optional[str] = None  # D9/D10：所选表达；None → 默认表达


def _matched_requirements(raw: Any, valid_ids: set, alias: str, warnings: List[SelectionWarning]) -> List[str]:
    if not isinstance(raw, list):
        return []
    matched: List[str] = []
    for value in raw:
        rid = value.strip() if isinstance(value, str) else None
        if rid is None or rid not in valid_ids:
            warnings.append(warn("UNKNOWN_REQUIREMENT", f"点 {alias} 引用了不存在的要求编号 {value!r}，已忽略"))
        elif rid not in matched:
            matched.append(rid)
    return matched


def _picked_expression(raw: Any, ref: PointRef, alias: str, warnings: List[SelectionWarning]) -> Optional[str]:
    """D9：校验 LLM 给的表达别名（m1…mN 对应候选顺序）。

    合法 → 返回该表达 id；缺失/None/空白 → None（默认表达）；
    不属于该点的候选 → None + UNKNOWN_EXPRESSION 告警。
    """
    from app.modules.resume_selection.prompts import MAX_EXPRESSIONS_PER_POINT, expression_candidates

    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    exprs = expression_candidates(ref.point)
    if len(exprs) <= 1:
        if isinstance(raw, str) and raw.strip():
            warnings.append(warn("UNKNOWN_EXPRESSION", f"点 {alias} 给了表达编号 {raw!r} 但该点没有多个候选表达，已回退默认"))
        return None
    text = raw.strip() if isinstance(raw, str) else None
    if text is not None and text.startswith("m") and text[1:].isdigit():
        index = int(text[1:])
        if 1 <= index <= min(len(exprs), MAX_EXPRESSIONS_PER_POINT):
            return exprs[index - 1]["id"]
    warnings.append(warn("UNKNOWN_EXPRESSION", f"点 {alias} 的表达编号 {raw!r} 不在该点候选里，已回退默认"))
    return None


def validate_points(raw_projects: List[Any], picks: List[Tuple[CandidateProject, str]],
                    refs: List[PointRef], requirements: List[SelectionRequirement]
                    ) -> Tuple[Dict[str, List[KeptPoint]], List[SelectionWarning]]:
    """第二层：项目组必须是第一层入选的，点必须属于该项目，不重复，必须带理由；顺序采用 LLM 的相关性顺序。
    最后没有点的入选项目不出现，并告警 PROJECT_WITHOUT_POINTS。"""
    warnings: List[SelectionWarning] = []
    selected = {project.alias for project, _ in picks}
    ref_by_alias = {ref.alias: ref for ref in refs}
    valid_ids = {r.id for r in requirements}
    kept: Dict[str, List[KeptPoint]] = {}
    seen_groups = set()
    seen_points = set()

    for item in raw_projects:
        try:
            group = _PROJECT_POINTS.validate_python(item)
        except ValidationError:
            warnings.append(warn("MALFORMED_ITEM", "第二层有一个项目组格式不对（缺少项目别名或点列表），已丢弃"))
            continue
        if group.project not in selected:
            warnings.append(warn("UNKNOWN_PROJECT", f"第二层给了第一层没有选中的项目 {group.project}，整组已丢弃"))
            continue
        if group.project in seen_groups:
            warnings.append(warn("DUPLICATE_PROJECT", f"第二层对项目 {group.project} 给了多个分组，保留第一组"))
            continue
        seen_groups.add(group.project)

        for raw_point in group.points:
            try:
                pick = _POINT_PICK.validate_python(raw_point)
            except ValidationError:
                warnings.append(warn("MALFORMED_ITEM", f"项目 {group.project} 下有一个点格式不对（缺少点别名或理由），已丢弃"))
                continue
            reason = clip_reason(pick.reason)
            if not reason:
                warnings.append(warn("MALFORMED_ITEM", f"点 {pick.point} 没有给出理由，已丢弃"))
                continue
            ref = ref_by_alias.get(pick.point)
            if ref is None:
                warnings.append(warn("UNKNOWN_POINT", f"选了不存在的点 {pick.point}，已丢弃"))
                continue
            if ref.project_alias != group.project:
                warnings.append(warn("POINT_NOT_IN_PROJECT", f"点 {ref.alias} 属于项目 {ref.project_alias}，不属于 {group.project}，已丢弃"))
                continue
            if ref.alias in seen_points:
                warnings.append(warn("DUPLICATE_POINT", f"点 {ref.alias} 重复出现，保留第一次"))
                continue
            seen_points.add(ref.alias)
            kept.setdefault(group.project, []).append(KeptPoint(
                ref=ref, reason=reason,
                expression_id=_picked_expression(pick.expression, ref, ref.alias, warnings),
                matched=_matched_requirements(pick.requirements, valid_ids, ref.alias, warnings)))

    for project, _ in picks:
        if project.alias not in kept:
            warnings.append(warn("PROJECT_WITHOUT_POINTS", f"入选项目 {project.alias} 没有可用的点，已不出现"))
    return kept, warnings


def compute_uncovered(requirements: List[SelectionRequirement],
                      kept: Dict[str, List[KeptPoint]]) -> List[SelectionRequirement]:
    """没被任何最终保留的点引用的要求，保持原顺序。不采信 LLM 自己声明的覆盖情况。"""
    covered = {rid for points in kept.values() for point in points for rid in point.matched}
    return [r for r in requirements if r.id not in covered]


def assemble_response(user_id: str, scenario: str, scenario_source: str,
                      requirements: List[SelectionRequirement],
                      picks: List[Tuple[CandidateProject, str]],
                      kept: Dict[str, List[KeptPoint]], hints: List[str],
                      warnings: List[SelectionWarning]) -> ResumeSelection:
    """内容取自点库（候选），LLM 只贡献选了谁、顺序、理由和对应的要求。
    picks 已经是候选顺序（模板顺序、时间倒序），模块按首次出现的顺序排，没有入选项目的模块不出现。
    D9：每点内容取自所选表达（未选时默认表达 = 点级镜像）；alternatives 为该点其余表达。
    alternatives 展示走 prompt 候选（≤5 条截断）；chosen 查找走全量 expressions。"""

    modules: Dict[str, SelectionModule] = {}
    for project, reason in picks:
        points = kept.get(project.alias)
        if not points:
            continue
        module = modules.setdefault(project.module_key, SelectionModule(
            key=project.module_key, title=project.module_title))
        info = project.project
        entries = []
        for k in points:
            # 全量 expressions 按 id 查找（不走 prompt 候选截断——用户可选任意表达）
            exprs = [e for e in k.ref.point.get("expressions") or [] if isinstance(e, dict)]
            chosen = None
            if k.expression_id is not None:
                chosen = next((e for e in exprs if e.get("id") == k.expression_id), None)
            if chosen is not None:
                line = chosen.get("line") or k.ref.point.get("line") or ""
                tags = list(chosen.get("tags") or [])
                metric = chosen.get("metric")
                direction = chosen.get("direction")
            else:
                # 未选或所选 id 无效 → 默认表达 = 点级镜像（D1）
                chosen = next((e for e in exprs if e.get("is_default")), None)
                line = k.ref.point.get("line") or ""
                tags = list(k.ref.point.get("tags") or [])
                metric = k.ref.point.get("metric")
                direction = None
            alternatives = [
                SelectedAlternative(
                    id=e.get("id") or "", line=e.get("line") or "",
                    tags=list(e.get("tags") or []), metric=e.get("metric"),
                    direction=e.get("direction"), is_default=bool(e.get("is_default")),
                )
                for e in exprs if e.get("id") != (chosen or {}).get("id")
            ]
            entries.append(SelectedPoint(
                id=k.ref.point["id"], line=line, tags=tags, metric=metric,
                reason=k.reason, matched_requirements=k.matched,
                expression_id=k.expression_id, direction=direction,
                alternatives=alternatives))
        module.projects.append(SelectedProjectEntry(
            project=SelectedProject(
                id=info["id"], name=info["name"], organization=info.get("organization", ""),
                role=info.get("role", ""), time=info.get("time", ""), type=info["type"]),
            reason=reason,
            points=entries,
        ))
    return ResumeSelection(
        user_id=user_id, scenario=scenario, scenario_source=scenario_source,
        jd_requirements=requirements, modules=list(modules.values()),
        uncovered_requirements=compute_uncovered(requirements, kept),
        hints=hints, warnings=warnings,
    )
