"""
Experience Migration
把旧的 STAR 经历按行规则拆成项目和经历点（不调用 LLM）
"""

import re
from typing import List, Tuple

from app.models import Experience, ProjectCreate

UNNAMED_PROJECT = "未命名项目"
_PROJECT_TYPES = {"internship", "project", "campus", "other"}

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

    star = exp.star
    candidates: List[str] = []
    if star:
        candidates += _lines(star.action) + _lines(star.result)
    raw_lines = _lines(exp.raw_input)
    if raw_lines and _is_title(raw_lines[0], [exp.company.strip(), exp.role.strip(), name]):
        raw_lines = raw_lines[1:]
    candidates += raw_lines

    lines = _dedupe(candidates, key=lambda v: _WHITESPACE.sub("", v))
    if not lines and (exp.description or "").strip():
        lines = [exp.description.strip()]

    tags = _dedupe([t.strip() for t in list(exp.tags) + list(star.tags if star else []) if t.strip()])
    return project, lines, tags
