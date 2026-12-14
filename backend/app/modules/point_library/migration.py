"""
Experience Migration
把旧的 STAR 经历按行规则拆成项目和经历点（不调用 LLM）
"""

import re
from typing import List, Optional, Tuple, get_args

from app.database import validate_user_id
from app.models import Experience, MigrationResult, PointCreate, ProjectCreate
from app.models.point import ProjectType
from app.modules.data_entry import ProfileService
from app.modules.point_library.service import PointLibraryService

UNNAMED_PROJECT = "未命名项目"
_PROJECT_TYPES = set(get_args(ProjectType))

# Leading list markers: "1." "1、" "1)" "(1)" "（1）" "-" "*" "•" "·".
# A number followed by another digit is kept ("1.5 倍提效" is content, not a marker).
_LIST_MARKER = re.compile(r"^(?:\d+[.、)）](?!\d)|[(（]\d+[)）]|[-*•·])\s*")
_WHITESPACE = re.compile(r"\s+")


def _clean(line: str) -> str:
    line = line.strip()
    return _LIST_MARKER.sub("", line, count=1).strip()


def _is_heading(line: str) -> bool:
    return line.endswith((":", "："))


def _lines(text: str) -> List[str]:
    return [line for line in (_clean(raw) for raw in (text or "").splitlines()) if line and not _is_heading(line)]


def _is_title(line: str, names: List[str]) -> bool:
    """The first raw_input line is a title when it and the company / role / project name contain one another."""
    return any(name and (name in line or line in name) for name in names)


def _dedupe(values: List[str], key=lambda v: v) -> List[str]:
    seen, result = set(), []
    for value in values:
        k = key(value)
        if k not in seen:
            seen.add(k)
            result.append(value)
    return result


def split_experience(exp: Experience) -> Tuple[ProjectCreate, List[str], List[str]]:
    """Return (project, point lines, tags) for one old experience."""
    name = (exp.company or "").strip() or (exp.role or "").strip() or UNNAMED_PROJECT
    project = ProjectCreate(
        name=name,
        organization=exp.company or "",
        role=exp.role or "",
        time=exp.time or "",
        type=exp.type if exp.type in _PROJECT_TYPES else "other",
    )

    # One source per experience, in priority order: raw_input, then STAR action/result, then description.
    # The STAR fields restate raw_input in compressed form, so using both yields near-duplicate points.
    star = exp.star
    # The title check looks only at raw_input's first non-empty line, before headings are dropped,
    # so a leading heading never makes the first real line look like a title.
    raw_lines = [line for line in (_clean(raw) for raw in (exp.raw_input or "").splitlines()) if line]
    if raw_lines and _is_title(raw_lines[0], [exp.company.strip(), exp.role.strip(), name]):
        raw_lines = raw_lines[1:]
    candidates = [line for line in raw_lines if not _is_heading(line)]
    if not candidates and star:
        candidates = _lines(star.action) + _lines(star.result)

    lines = _dedupe(candidates, key=lambda v: _WHITESPACE.sub("", v))
    if not lines and (exp.description or "").strip():
        lines = [exp.description.strip()]

    tags = _dedupe([t.strip() for t in list(exp.tags) + list(star.tags if star else []) if t.strip()])
    return project, lines, tags


async def migrate_experiences(user_id: str, service: Optional[PointLibraryService] = None) -> MigrationResult:
    """Copy the user's not-yet-migrated old experiences into the point library.

    Reads old experiences through ProfileService (which normalizes every stored shape) and never
    writes them. The point library is then read, changed and saved in one synchronous step.
    """
    service = service or PointLibraryService()
    validate_user_id(user_id)
    profile = await ProfileService.get_profile(user_id)
    experiences = profile.experiences if profile else []

    data = service._load(user_id)
    migrated = data.setdefault("migrated_experience_ids", [])
    projects_created = points_created = skipped = 0
    for exp in experiences:
        if exp.id in migrated:
            skipped += 1
            continue
        project_request, lines, tags = split_experience(exp)
        project = service._add_project(data, project_request, source_experience_id=exp.id)
        projects_created += 1
        for line in lines:
            request = PointCreate(project_id=project.id, line=line, tags=tags, status="confirmed", actor="human")
            service._add_point(data, request, action="migrate")
            points_created += 1
        migrated.append(exp.id)

    if projects_created:
        service._save(user_id, data)
    return MigrationResult(
        projects_created=projects_created,
        points_created=points_created,
        skipped_experiences=skipped,
    )
