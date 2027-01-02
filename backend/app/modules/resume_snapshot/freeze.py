"""
冻结：把用户选定的项目和点整理成简历快照的模块。

输入是变更 2 的 `build_structure` 的输出（只含 confirmed、locked 的点，按场景模板组装），
所以"选中的点必须可用"由它保证；这里只做选择的校验和拷贝，不读文件、不调用 LLM。
"""

import copy
from typing import Dict, List

from app.exceptions import ResumeSnapshotException
from app.models import ResumeModule, ResumeStructure, SelectionItem
from app.models.resume_snapshot import TITLE_MAX_CHARS, truncate_id
from app.models.resume_structure import EXPERIENCE_MODULES

UNTITLED = "未命名简历"
PROJECT_FIELDS = ("id", "name", "organization", "role", "time", "type")
POINT_FIELDS = ("id", "line", "tags", "metric", "version", "expression_id", "direction")


def default_title(company: str, position: str) -> str:
    parts = [part for part in (company, position) if part]
    title = " · ".join(parts) if parts else UNTITLED
    return title[:TITLE_MAX_CHARS]


def _invalid(reason: str, **ids: str) -> ResumeSnapshotException:
    return ResumeSnapshotException(
        message=f"Invalid selection: {reason}", code="INVALID_SELECTION", status_code=400,
        details={"reason": reason, **{key: truncate_id(value) for key, value in ids.items()}},
    )


def _pick(source: dict, fields) -> dict:
    return {name: copy.deepcopy(source.get(name)) for name in fields}


def _frozen_point(point: dict, expression_id: object) -> dict:
    """D10：冻结一个点——内容取自所选表达；未选或所选表达不存在时读默认表达（点级镜像）。

    在**全量** expressions 里按 id 查找（不走 prompt 候选的 5 条截断——用户可选任意表达，
    截断只影响 LLM 候选块）。新快照恒含 `expression_id`（所选表达 id 或 None=默认）。
    """
    frozen = {name: copy.deepcopy(point.get(name)) for name in ("id", "version")}
    exprs = [e for e in point.get("expressions") or [] if isinstance(e, dict)]
    chosen = None
    if expression_id:
        chosen = next((e for e in exprs if e.get("id") == expression_id), None)
    if chosen is None:
        chosen = next((e for e in exprs if e.get("is_default")), None)
    if chosen is not None:
        frozen["line"] = chosen.get("line") or point.get("line") or ""
        frozen["tags"] = copy.deepcopy(chosen.get("tags") or [])
        frozen["metric"] = chosen.get("metric")
        frozen["direction"] = chosen.get("direction")
        frozen["expression_id"] = chosen.get("id")
    else:
        # 旧形状点（无 expressions）：直接用点级镜像，expression_id 置 None
        frozen["line"] = point.get("line") or ""
        frozen["tags"] = copy.deepcopy(point.get("tags") or [])
        frozen["metric"] = point.get("metric")
        frozen["direction"] = None
        frozen["expression_id"] = None
    return frozen


def freeze_selection(structure: ResumeStructure, selection: List[SelectionItem]) -> List[ResumeModule]:
    """校验选择并冻结成模块：档案模块深拷贝，经历模块只留选中的项目和点（同一模块内按请求顺序）。

    检查顺序固定：项目重复 → 项目是否可用 → 逐个点依次查重复、是否存在、是否属于该项目；遇到第一个问题就抛出。
    """
    project_module: Dict[str, str] = {}
    project_entry: Dict[str, dict] = {}
    point_owner: Dict[str, str] = {}
    point_data: Dict[str, dict] = {}
    for module in structure.modules:
        if module.key not in EXPERIENCE_MODULES:
            continue
        for entry in module.content:
            project_id = entry["project"]["id"]
            project_module[project_id] = module.key
            project_entry[project_id] = entry["project"]
            for point in entry["points"]:
                point_owner[point["id"]] = project_id
                point_data[point["id"]] = point

    seen_projects = set()
    for item in selection:
        if item.project_id in seen_projects:
            raise _invalid("duplicate_project", project_id=item.project_id)
        seen_projects.add(item.project_id)
    for item in selection:
        if item.project_id not in project_entry:
            raise _invalid("unknown_project", project_id=item.project_id)
    seen_points = set()
    for item in selection:
        for point_id in item.point_ids:
            if point_id in seen_points:
                raise _invalid("duplicate_point", project_id=item.project_id, point_id=point_id)
            seen_points.add(point_id)
            if point_id not in point_owner:
                raise _invalid("unknown_point", project_id=item.project_id, point_id=point_id)
            if point_owner[point_id] != item.project_id:
                raise _invalid("point_not_in_project", project_id=item.project_id, point_id=point_id)
            # D10：expression_id 给出时 MUST 是该点的表达之一，否则按无效选择处理
            wanted = (item.expressions or {}).get(point_id)
            if wanted:
                known = {e.get("id") for e in point_data[point_id].get("expressions") or [] if isinstance(e, dict)}
                if wanted not in known:
                    raise _invalid("unknown_expression", project_id=item.project_id, point_id=point_id)

    chosen: Dict[str, List[dict]] = {}
    for item in selection:
        expressions = item.expressions or {}
        chosen.setdefault(project_module[item.project_id], []).append({
            "project": _pick(project_entry[item.project_id], PROJECT_FIELDS),
            "points": [_frozen_point(point_data[point_id], expressions.get(point_id))
                       for point_id in item.point_ids],
        })

    modules: List[ResumeModule] = []
    for module in structure.modules:
        if module.key in EXPERIENCE_MODULES:
            if module.key in chosen:
                modules.append(ResumeModule(key=module.key, title=module.title, content=chosen[module.key]))
        else:
            modules.append(ResumeModule(key=module.key, title=module.title, content=copy.deepcopy(module.content)))
    return modules


def refresh(snapshot_modules: List[ResumeModule], structure: ResumeStructure):
    """同步点库最新：返回 (新模块列表, 未同步的点, 被丢弃的档案模块)。

    选择的点、顺序、所在模块都不变。点只有在当前仍可用且仍属于同一项目时才刷新
    line、tags、metric、version；否则保留原文并列入未同步。项目的 name、organization、role、time 取最新，type 保持冻结。
    档案模块以当前档案为准；之前有、现在为空的列入丢弃。
    """
    current_project: Dict[str, dict] = {}
    current_point: Dict[str, tuple] = {}
    for module in structure.modules:
        if module.key in EXPERIENCE_MODULES:
            for entry in module.content:
                project_id = entry["project"]["id"]
                current_project[project_id] = entry["project"]
                for point in entry["points"]:
                    current_point[point["id"]] = (project_id, point)

    unsynced: List[dict] = []
    refreshed: Dict[str, ResumeModule] = {}
    for module in snapshot_modules:
        if module.key not in EXPERIENCE_MODULES:
            continue
        entries = []
        for entry in copy.deepcopy(module.content):
            project = entry["project"]
            latest = current_project.get(project["id"])
            if latest is not None:
                for name in ("name", "organization", "role", "time"):
                    project[name] = copy.deepcopy(latest.get(name))
            for point in entry["points"]:
                found = current_point.get(point["id"])
                if found is not None and found[0] == project["id"]:
                    latest_point = found[1]
                    # D10：同步按快照记录的所选表达（expression_id 为 None → 默认表达）
                    synced = _frozen_point(latest_point, point.get("expression_id"))
                    for name in ("line", "tags", "metric", "version", "direction", "expression_id"):
                        point[name] = copy.deepcopy(synced.get(name))
                else:
                    unsynced.append({
                        "point_id": point["id"], "project_id": project["id"], "line": point["line"],
                        "reason": "moved" if found is not None else "unavailable",
                    })
            entries.append(entry)
        refreshed[module.key] = ResumeModule(key=module.key, title=module.title, content=entries)

    current_profile_keys = {m.key for m in structure.modules if m.key not in EXPERIENCE_MODULES}
    dropped = [m.key for m in snapshot_modules if m.key not in EXPERIENCE_MODULES and m.key not in current_profile_keys]

    modules: List[ResumeModule] = []
    for module in structure.modules:
        if module.key in EXPERIENCE_MODULES:
            if module.key in refreshed:
                modules.append(refreshed.pop(module.key))
        else:
            modules.append(ResumeModule(key=module.key, title=module.title, content=copy.deepcopy(module.content)))
    modules.extend(refreshed.values())  # experience modules the current template no longer lists go last
    return modules, unsynced, dropped
