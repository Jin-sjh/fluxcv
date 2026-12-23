"""
Deterministic cleaning for LLM-extracted resume projects and points.

Pure functions: no I/O, no LLM, no DATA_DIR access.
"""

from typing import Any, Dict, List, Optional

from app.models.point import ProjectType
from app.models.resume_import import (
    IMPORT_LINE_MAX_CHARS,
    IMPORT_METRIC_MAX_CHARS,
    IMPORT_POINTS_PER_PROJECT_MAX,
    IMPORT_PROJECTS_MAX,
    IMPORT_TAG_MAX_CHARS,
    IMPORT_TAGS_MAX,
)
from app.modules.point_library.service import line_key

_VALID_TYPES = set(ProjectType.__args__)


def clean_text(value: Any) -> str:
    """Fold control chars and whitespace into single spaces; never returns None."""
    if value is None:
        return ""
    text = str(value)
    out = []
    for ch in text:
        if ch.isspace() or ord(ch) < 32 or ord(ch) == 127:
            out.append(" ")
        else:
            out.append(ch)
    return " ".join("".join(out).split())


def clean_line(value: Any) -> Optional[str]:
    """Fold a point line; None if empty or longer than the limit."""
    text = clean_text(value)
    if not text or len(text) > IMPORT_LINE_MAX_CHARS:
        return None
    return text


def clean_tags(value: Any) -> List[str]:
    """Drop empty/duplicated/over-long tags; keep at most IMPORT_TAGS_MAX."""
    if not isinstance(value, (list, tuple)):
        return []
    seen = set()
    kept: List[str] = []
    for raw in value:
        tag = clean_text(raw)
        if not tag or len(tag) > IMPORT_TAG_MAX_CHARS or tag.casefold() in seen:
            continue
        seen.add(tag.casefold())
        kept.append(tag)
        if len(kept) >= IMPORT_TAGS_MAX:
            break
    return kept


def clean_metric(value: Any) -> Optional[str]:
    """Fold metric; None if empty or longer than the limit."""
    text = clean_text(value)
    if not text or len(text) > IMPORT_METRIC_MAX_CHARS:
        return None
    return text


def fallback_type(value: Any) -> str:
    """Return a valid ProjectType or 'other'."""
    if isinstance(value, str) and value in _VALID_TYPES:
        return value
    return "other"


def _clean_point(raw: Any, seen_lines: set) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    line = clean_line(raw.get("line"))
    if line is None:
        return None
    key = line_key(line)
    if key in seen_lines:
        return None
    seen_lines.add(key)
    return {
        "line": line,
        "tags": clean_tags(raw.get("tags")),
        "metric": clean_metric(raw.get("metric")),
    }


def _clean_project(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    name = clean_text(raw.get("name"))
    if not name:
        return None
    seen_lines = set()
    points: List[Dict[str, Any]] = []
    raw_points = raw.get("points")
    if isinstance(raw_points, (list, tuple)):
        for rp in raw_points:
            pt = _clean_point(rp, seen_lines)
            if pt is not None:
                points.append(pt)
                if len(points) >= IMPORT_POINTS_PER_PROJECT_MAX:
                    break
    return {
        "name": name,
        "organization": clean_text(raw.get("organization")),
        "role": clean_text(raw.get("role")),
        "time": clean_text(raw.get("time")),
        "type": fallback_type(raw.get("type")),
        "points": points,
    }


def clean_projects(raw: Any) -> List[Dict[str, Any]]:
    """Lenient top-level cleaning of LLM project candidates."""
    if not isinstance(raw, (list, tuple)):
        return []
    projects: List[Dict[str, Any]] = []
    for rp in raw:
        proj = _clean_project(rp)
        if proj is not None:
            projects.append(proj)
            if len(projects) >= IMPORT_PROJECTS_MAX:
                break
    return projects
