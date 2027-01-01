"""
Deterministic duplicate matching for resume import.

Pure functions: no I/O, no LLM, no DATA_DIR access.
"""

from difflib import SequenceMatcher
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from app.models.point import ExperiencePoint, Project
from app.modules.point_library.service import line_key
from app.modules.resume_import import cleaning

PROJECT_SIMILAR_THRESHOLD = 0.75
PROJECT_NAME_KEY_MIN_CHARS = 4
POINT_SIMILAR_THRESHOLD = 0.85
MAX_PROJECT_CANDIDATES = 3


def norm(text: Any) -> str:
    """Remove whitespace and punctuation, then casefold."""
    return cleaning.norm(text)


def similarity(a: Any, b: Any) -> float:
    """Case-insensitive punctuation-insensitive similarity in [0, 1]."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    return SequenceMatcher(None, na, nb).ratio()


def _name_reasons(candidate_name: Any, existing_name: Any) -> List[str]:
    na, nb = norm(candidate_name), norm(existing_name)
    if not na or not nb:
        return []
    if na == nb:
        return ["same_name"]
    reasons: List[str] = []
    if SequenceMatcher(None, na, nb).ratio() >= PROJECT_SIMILAR_THRESHOLD:
        reasons.append("similar_name")
    shorter, longer = sorted((na, nb), key=len)
    if len(shorter) >= PROJECT_NAME_KEY_MIN_CHARS and shorter in longer:
        reasons.append("name_contains")
    else:
        prefix = 0
        for left, right in zip(na, nb):
            if left != right:
                break
            prefix += 1
        if prefix >= PROJECT_NAME_KEY_MIN_CHARS:
            reasons.append("name_prefix")
    return reasons


def _project_reasons(candidate: Dict[str, Any], existing: Project) -> List[str]:
    reasons = _name_reasons(candidate.get("name"), existing.name)
    org, role, tm = (norm(candidate.get(k)) for k in ("organization", "role", "time"))
    org_same = bool(org) and org == norm(existing.organization)
    time_same = bool(tm) and tm == norm(existing.time)
    role_same = role == norm(existing.role)
    if org_same and role_same and time_same:
        reasons.append("same_org_role_time")
    elif org_same and time_same:
        reasons.append("same_org_time")
    return reasons


def _candidate_entry(
    existing: Project, reasons: List[str], kind: str, score: float
) -> Dict[str, Any]:
    return {
        "project_id": existing.id,
        "name": existing.name,
        "organization": existing.organization,
        "role": existing.role,
        "time": existing.time,
        "kind": kind,
        "reasons": reasons,
        "_score": score,
    }


def _match_score(reasons: Iterable[str], sim: float) -> float:
    score = sim
    if "name_contains" in reasons:
        score += 0.5
    if "name_prefix" in reasons:
        score += 0.25
    if "same_org_time" in reasons:
        score += 0.6
    return score


def match_project(candidate: Dict[str, Any], projects: Sequence[Project]) -> Dict[str, Any]:
    """Match a cleaned project candidate against existing point-library projects."""
    hits: List[Tuple[Tuple[int, float], Dict[str, Any]]] = []
    for existing in projects:
        reasons = _project_reasons(candidate, existing)
        if not reasons:
            continue
        sim = similarity(candidate.get("name"), existing.name)
        score = _match_score(reasons, sim)
        kind = "existing" if ("same_name" in reasons or "same_org_role_time" in reasons) else "possible_duplicate"
        entry = _candidate_entry(existing, reasons, kind, score)
        # Sort key: kind priority (existing first), then weighted match score descending.
        priority = 2 if kind == "existing" else 1
        hits.append(((priority, score), entry))
    hits.sort(key=lambda pair: pair[0], reverse=True)
    candidates = [entry for _, entry in hits[:MAX_PROJECT_CANDIDATES]]
    for entry in candidates:
        entry.pop("_score", None)
    if not candidates:
        return {"kind": "new", "candidates": []}
    kind = "existing" if any(c["kind"] == "existing" for c in candidates) else "possible_duplicate"
    return {"kind": kind, "candidates": candidates}


def match_point(
    candidate: Dict[str, Any],
    target_project_id: str,
    points: Iterable[ExperiencePoint],
    seen_in_batch: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Match a cleaned point candidate against points in a target project."""
    line = candidate["line"]
    key = norm(line)
    if seen_in_batch is not None and key in {norm(s) for s in seen_in_batch}:
        return {"kind": "existing", "existing_point_id": None, "existing_project_id": target_project_id, "existing_line": line}

    best: Optional[Tuple[float, ExperiencePoint]] = None
    for pt in points:
        if pt.project_id != target_project_id:
            continue
        if norm(pt.line) == key:
            return {
                "kind": "existing",
                "existing_point_id": pt.id,
                "existing_project_id": target_project_id,
                "existing_line": pt.line,
            }
        sim = similarity(line, pt.line)
        if sim >= POINT_SIMILAR_THRESHOLD and (best is None or sim > best[0]):
            best = (sim, pt)
    if best is not None:
        return {
            "kind": "possible_duplicate",
            "existing_point_id": best[1].id,
            "existing_project_id": target_project_id,
            "existing_line": best[1].line,
        }
    return {"kind": "none"}


_ELIGIBLE_STATUSES = {"draft", "suggested", "confirmed"}


def is_suggestable_point(point: ExperiencePoint) -> bool:
    """Whether a point can receive suggested updates (ai or ai_edited_by_human source, eligible status).

    D2：首次确认更新后 source 由 ai 变为 ai_edited_by_human；不放宽会让第二次建议成为死路。
    """
    return point.source in ("ai", "ai_edited_by_human") and point.status in _ELIGIBLE_STATUSES


def eligible_suggested_update(
    candidate: Dict[str, Any],
    points: Sequence[ExperiencePoint],
    project_names: Dict[str, str],
) -> Optional[Dict[str, Any]]:
    """Validate and normalize a suggested update against the current point snapshot."""
    point_id = candidate.get("point_id")
    point = next((p for p in points if p.id == point_id), None)
    if point is None:
        return None
    if not is_suggestable_point(point):
        return None

    new_line = cleaning.clean_line(candidate.get("new_line")) if candidate.get("new_line") is not None else None
    new_tags = cleaning.clean_tags(candidate.get("new_tags")) if candidate.get("new_tags") is not None else None
    new_metric = cleaning.clean_metric(candidate.get("new_metric")) if candidate.get("new_metric") is not None else None
    new_direction = cleaning.clean_text(candidate.get("direction")) if candidate.get("direction") is not None else None

    new_fields: Dict[str, Any] = {}
    if new_line is not None and new_line != point.line:
        new_fields["line"] = new_line
    if new_tags is not None and new_tags != point.tags:
        new_fields["tags"] = new_tags
    if new_metric is not None and new_metric != point.metric:
        new_fields["metric"] = new_metric
    if new_direction:
        new_fields["direction"] = new_direction
    if not new_fields:
        return None

    return {
        "point_id": point.id,
        "project_id": point.project_id,
        "project_name": project_names.get(point.project_id, ""),
        "old": {"line": point.line, "tags": point.tags, "metric": point.metric},
        "new": new_fields,
        "expected_version": point.version,
    }
