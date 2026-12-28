"""User id validation and storage-key encoding helpers."""

import re

from app.exceptions import PointLibraryException

USER_ID_MAX_CHARS = 64
_USER_ID_PATTERN = re.compile(rf"^[A-Za-z0-9_-]{{1,{USER_ID_MAX_CHARS}}}$")
_UPPER_LETTER_PATTERN = re.compile(r"[A-Z]")


def validate_user_id(user_id: str) -> str:
    """Only safe characters may be used in storage keys and backup names."""
    if not isinstance(user_id, str) or not _USER_ID_PATTERN.fullmatch(user_id):
        raise PointLibraryException(
            message="Invalid user id",
            code="INVALID_USER_ID",
            status_code=400,
            details={"user_id": str(user_id)[:USER_ID_MAX_CHARS]},
        )
    return user_id


def _encoded_user_id(user_id: str) -> str:
    """Escape upper-case letters so ids differing only in case stay distinct."""
    validated = validate_user_id(user_id)
    return _UPPER_LETTER_PATTERN.sub(lambda match: f"%{ord(match.group()):02X}", validated)
