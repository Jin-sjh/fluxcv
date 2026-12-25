"""
Deterministic cleaning for LLM-extracted resume projects and points.

Pure functions: no I/O, no LLM, no DATA_DIR access.
"""

from typing import Any, Dict, List, Optional
import re
import unicodedata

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

_PUNCT_RE = re.compile(r"[\W_]+", re.UNICODE)
IMPORT_PROFILE_TEXT_LIMITS = {
    "name": 100, "phone": 50, "email": 100,
    "school": 100, "major": 100, "degree": 50, "time": 100,
    "gpa": 50, "ranking": 50, "self_evaluation": 2000,
    "certificate_name": 100, "certificate_detail": 100,
}
IMPORT_PROFILE_LIST_ITEM_MAX = 100
IMPORT_PROFILE_LIST_MAX = 50
IMPORT_PROFILE_EDUCATION_MAX = 20
IMPORT_PROFILE_CERTIFICATES_MAX = 20


def norm(value: Any) -> str:
    """Normalize for duplicate keys: NFKC, strip punctuation/whitespace, casefold."""
    if value is None:
        return ""
    return _PUNCT_RE.sub("", unicodedata.normalize("NFKC", str(value))).casefold()


def _clean_profile_text(value: Any, limit: int) -> Optional[str]:
    text = clean_text(value)
    if not text or len(text) > limit:
        return None
    return text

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


def clean_profile(raw: Any) -> Optional[Dict[str, Any]]:
    """Lenient cleaning of LLM-extracted profile candidates; None if nothing valid."""
    if not isinstance(raw, dict):
        return None

    basic_raw = raw.get("basic_info") if isinstance(raw.get("basic_info"), dict) else {}
    basic_info = {
        k: _clean_profile_text(basic_raw.get(k), IMPORT_PROFILE_TEXT_LIMITS[k])
        for k in ("name", "phone", "email")
    }

    def _clean_str_list(value: Any) -> List[str]:
        if not isinstance(value, (list, tuple)):
            return []
        seen = set()
        out: List[str] = []
        for item in value:
            if not isinstance(item, str):
                continue
            text = clean_text(item)
            if not text or len(text) > IMPORT_PROFILE_LIST_ITEM_MAX:
                continue
            key = norm(text)
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(text)
            if len(out) >= IMPORT_PROFILE_LIST_MAX:
                break
        return out

    education_raw = raw.get("education")
    education: List[Dict[str, Any]] = []
    if isinstance(education_raw, (list, tuple)):
        seen_edu = set()
        for item in education_raw:
            if not isinstance(item, dict):
                continue
            fields = {
                k: _clean_profile_text(item.get(k), IMPORT_PROFILE_TEXT_LIMITS[k])
                for k in ("school", "major", "degree", "time", "gpa", "ranking")
            }
            if not any(fields[k] for k in ("school", "major", "degree", "time", "gpa", "ranking")):
                continue
            key = tuple(norm(fields[k] or "") for k in ("school", "major", "degree", "time"))
            if key in seen_edu:
                continue
            seen_edu.add(key)
            education.append(fields)
            if len(education) >= IMPORT_PROFILE_EDUCATION_MAX:
                break

    certificates_raw = raw.get("certificates")
    certificates: List[Dict[str, Any]] = []
    if isinstance(certificates_raw, (list, tuple)):
        seen_cert = set()
        for item in certificates_raw:
            if not isinstance(item, dict):
                continue
            name = _clean_profile_text(item.get("name"), IMPORT_PROFILE_TEXT_LIMITS["certificate_name"])
            if not name:
                continue
            key = norm(name)
            if key in seen_cert:
                continue
            seen_cert.add(key)
            certificates.append({
                "name": name,
                "detail": _clean_profile_text(item.get("detail"), IMPORT_PROFILE_TEXT_LIMITS["certificate_detail"]),
            })
            if len(certificates) >= IMPORT_PROFILE_CERTIFICATES_MAX:
                break

    result: Dict[str, Any] = {
        "basic_info": basic_info,
        "education": education,
        "skills": _clean_str_list(raw.get("skills")),
        "honors": _clean_str_list(raw.get("honors")),
        "certificates": certificates,
        "self_evaluation": _clean_profile_text(raw.get("self_evaluation"), IMPORT_PROFILE_TEXT_LIMITS["self_evaluation"]),
    }
    if not any([
        any(basic_info.values()), education, result["skills"],
        result["honors"], certificates, result["self_evaluation"],
    ]):
        return None
    return result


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
