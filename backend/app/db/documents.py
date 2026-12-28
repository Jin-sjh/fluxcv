"""Pure profile document conversion helpers (no database access)."""

from typing import Any

# Profile fields added by change resume-structure, stored under user_profile as-is.
PROFILE_EXTRA_KEYS = ("job_intention", "certificates", "self_evaluation", "default_scenario")


def legacy_profile_document(user_id: str, payload: Any) -> dict:
    """Convert a legacy user JSON payload to the flat profile document shape.

    Mirrors the conversion of the old file loader: non-object ``user_profile``
    and ``basic_info`` are treated as empty, list fields default to ``[]``,
    extra profile keys are copied only when present, and timestamps are not
    copied.
    """
    user_profile = payload.get("user_profile") if isinstance(payload, dict) else None
    if not isinstance(user_profile, dict):
        user_profile = {}
    basic_info = user_profile.get("basic_info")
    if not isinstance(basic_info, dict):
        basic_info = {}

    document = {
        "user_id": user_id,
        "name": basic_info.get("name"),
        "phone": basic_info.get("phone"),
        "email": basic_info.get("email"),
        "education": user_profile.get("education", []),
        "skills": user_profile.get("skills", []),
        "honors": user_profile.get("honors", []),
    }
    for key in PROFILE_EXTRA_KEYS:
        if key in user_profile:
            document[key] = user_profile[key]
    return document
