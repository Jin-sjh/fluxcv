"""
Login session tokens: HS256 JWTs anchored to the account record.

Payload is exactly ``{sub, ver, sid, exp}``: the account's immutable
``user_id``, the password version at signing time, a random session id, and
the expiry. A token is a valid session only when the signature and expiry
check out, the account is active, ``ver`` still matches the account's current
password version, and ``sid`` is listed in the account's
``active_sessions`` — so logout, password change and governance disable/delete
invalidate every previously issued token.

Change: user-auth (design Decisions 1, 2, 4); account-governance (D3).
"""

import secrets
import time
from typing import Any, Dict

import jwt

from app.config import settings
from app.exceptions import AuthNotConfigured, FluxCVException
from app.services import accounts
from app.utils import get_logger

logger = get_logger(__name__)


class InvalidSession(FluxCVException):
    """The token is missing, malformed, expired, or no longer an active session."""

    log_level = "warning"

    def __init__(self, message: str = "登录会话缺失、无效或已过期"):
        super().__init__(
            message=message,
            code="UNAUTHORIZED",
            status_code=401,
        )


def require_secret() -> str:
    """Return the configured JWT secret or raise AuthNotConfigured (503)."""
    secret = settings.fluxcv_jwt_secret
    if not secret:
        raise AuthNotConfigured()
    return secret


def issue_token(account: Dict[str, Any]) -> str:
    """Sign a session token for the account and register its sid as active."""
    secret = require_secret()
    sid = secrets.token_hex(16)
    payload = {
        "sub": account["user_id"],
        "ver": account["password_version"],
        "sid": sid,
        "exp": int(time.time()) + int(settings.FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS) * 86400,
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    accounts.record_session(account["username_lower"], sid)
    return token


def verify_token(token: Any) -> Dict[str, Any]:
    """Validate a session token and return its identity; raise InvalidSession."""
    secret = require_secret()
    if not isinstance(token, str) or not token:
        raise InvalidSession()
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise InvalidSession()

    account = accounts.find_account_by_user_id(payload.get("sub"))
    if account is None:
        raise InvalidSession()
    if account["status"] != "active":
        raise InvalidSession()
    if payload.get("ver") != account["password_version"]:
        raise InvalidSession()
    sid = payload.get("sid")
    if not sid or sid not in account["active_sessions"]:
        raise InvalidSession()

    return {
        "user_id": account["user_id"],
        "username": account["username"],
        "username_lower": account["username_lower"],
        "sid": sid,
    }


def revoke_session(token: str) -> None:
    """Logout: validate the token, then drop its sid from active sessions."""
    identity = verify_token(token)
    accounts.remove_session(identity["username_lower"], identity["sid"])
