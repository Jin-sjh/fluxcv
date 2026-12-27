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


def _project_reasons(candidate: Dict[str, Any], existing: Project) -> List[str]:
    reasons: List[str] = []
    if norm(candidate.get("name")) == norm(existing.name):
        reasons.append("same_name")
    elif similarity(candidate.get("name"), existing.name) >= PROJECT_SIMILAR_THRESHOLD:
        reasons.append("similar_name")
    org, role, tm = (norm(candidate.get(k)) for k in ("organization", "role", "time"))
    if org and org == norm(existing.organization) and role == norm(existing.role) and tm == norm(existing.time):
        reasons.append("same_org_role_time")
    return reasons


def _candidate_entry(existing: Project, reasons: List[str], sim: float) -> Dict[str, Any]:
    return {
        "project_id": existing.id,
        "name": existing.name,
        "organization": existing.organization,
        "role": existing.role,
        "time": existing.time,
        "kind": "reasons_kind",
        "reasons": reasons,
        "_sim": sim,
    }


def match_project(candidate: Dict[str, Any], projects: Sequence[Project]) -> Dict[str, Any]:
    """Match a cleaned project candidate against existing point-library projects."""
    hits: List[Tuple[float, Dict[str, Any]]] = []
    for existing in projects:
        reasons = _project_reasons(candidate, existing)
        if not reasons:
            continue
        sim = similarity(candidate.get("name"), existing.name)
        entry = _candidate_entry(existing, reasons, sim)
        kind = "existing" if ("same_name" in reasons or "same_org_role_time" in reasons) else "possible_duplicate"
        entry["kind"] = kind
        # Sort key: kind priority (existing first), then similarity descending.
        priority = 2 if kind == "existing" else 1
        hits.append((priority + sim, entry))
    hits.sort(key=lambda pair: pair[0], reverse=True)
    candidates = [entry for _, entry in hits[:MAX_PROJECT_CANDIDATES]]
    for entry in candidates:
        entry.pop("_sim", None)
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
    """Whether a point can receive suggested updates (source ai, eligible status)."""
    return point.source == "ai" and point.status in _ELIGIBLE_STATUSES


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

    new_fields: Dict[str, Any] = {}
    if new_line is not None and new_line != point.line:
        new_fields["line"] = new_line
    if new_tags is not None and new_tags != point.tags:
        new_fields["tags"] = new_tags
    if new_metric is not None and new_metric != point.metric:
        new_fields["metric"] = new_metric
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
