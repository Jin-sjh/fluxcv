"""
Access control for the /api surface: the gateway double gate (change user-auth).

Two faces split by path:
- ops face (admin token): /api/config GET+POST, /api/config/api-key DELETE,
  /api/test-connection POST, /api/profiles GET — operations and diagnostics,
  guarded by require_admin_token.
- session face (every other /api path): a Bearer login session issued by
  /api/auth/*. The ASGI gate resolves it before routing and hangs the identity
  on request.state; business routers also declare require_current_user.

Public routes (health, vocabulary, scenarios, docs, logo files, auth
register/login) skip both gates. Failures are FluxCVException subclasses with
log_level "warning" so unauthenticated probes do not log as errors.
"""

import hmac
import re
from typing import Any, Dict, Optional

from fastapi import Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.exceptions import AccessDenied, FluxCVException
from app.services.tokens import InvalidSession, verify_token
from app.utils import get_logger

logger = get_logger(__name__)

TOKEN_HEADER = "X-Admin-Token"
NOT_CONFIGURED_MESSAGE = "服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启"


class AdminTokenNotConfigured(FluxCVException):
    """The server has no admin token: protected routes refuse every request."""

    log_level = "warning"

    def __init__(self):
        super().__init__(
            message=NOT_CONFIGURED_MESSAGE,
            code="ADMIN_TOKEN_NOT_CONFIGURED",
            status_code=503,
        )


class AdminTokenInvalid(FluxCVException):
    """The request carries no token or a wrong one."""

    log_level = "warning"

    def __init__(self):
        super().__init__(
            message="管理令牌缺失或不正确",
            code="UNAUTHORIZED",
            status_code=401,
        )


def _presented_token(request: Request) -> str:
    """Token from X-Admin-Token; Authorization: Bearer is used when that header is absent or blank."""
    value: Optional[str] = request.headers.get(TOKEN_HEADER)
    if not (value or "").strip():
        auth = request.headers.get("Authorization", "")
        if auth[:7].lower() == "bearer ":
            value = auth[7:]
    return (value or "").strip()


async def require_admin_token(request: Request) -> None:
    """FastAPI dependency. Reads the setting on every request (no caching)."""
    expected = (settings.FLUXCV_ADMIN_TOKEN or "").strip()
    if not expected:
        raise AdminTokenNotConfigured()
    presented = _presented_token(request)
    # Compare bytes: Starlette decodes headers as latin-1, and compare_digest
    # raises TypeError on non-ASCII str arguments.
    if not presented or not hmac.compare_digest(
        presented.encode("utf-8"), expected.encode("utf-8")
    ):
        raise AdminTokenInvalid()


async def require_current_user(request: Request) -> Dict[str, Any]:
    """FastAPI dependency: the session identity the gate resolved into request.state."""
    identity = getattr(request.state, "identity", None)
    if identity is None:
        raise InvalidSession()
    return identity


def ensure_own_identity(user_id: str, identity: Dict[str, Any]) -> None:
    """Decision 7: a path/body user_id must equal the session identity (403)."""
    if user_id != identity["user_id"]:
        raise AccessDenied()


# Requests that need no token at all: (method, path).
PUBLIC_REQUESTS = {
    ("GET", "/health"),
    ("GET", "/api/health"),
    ("GET", "/api/tags/vocabulary"),
    ("GET", "/api/scenarios"),
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("GET", "/docs"),
    ("GET", "/docs/oauth2-redirect"),
    ("GET", "/redoc"),
    ("GET", "/openapi.json"),
}

# Public GET patterns: only uploaded logo image URLs (random 32-hex names) skip the token.
PUBLIC_GET_PATTERNS = (
    re.compile(r"^/uploads/logos/[0-9a-f]{32}\.(?:png|jpg|webp|gif)$"),
)

# Ops face: operations and diagnostics behind the admin token.
OPS_REQUESTS = {
    ("GET", "/api/config"),
    ("POST", "/api/config"),
    ("DELETE", "/api/config/api-key"),
    ("POST", "/api/test-connection"),
    ("GET", "/api/profiles"),
    ("GET", "/api/admin/accounts"),
    ("GET", "/api/admin/account-events"),
    ("POST", "/api/admin/accounts/disable"),
    ("POST", "/api/admin/accounts/enable"),
    ("POST", "/api/admin/accounts/revoke-sessions"),
    ("POST", "/api/admin/accounts/delete"),
    ("GET", "/api/admin/credits"),
    ("GET", "/api/admin/credit-transactions"),
    ("POST", "/api/admin/credits/adjust"),
}


def _bearer_token(request: Request) -> Optional[str]:
    auth = request.headers.get("Authorization", "")
    scheme, _, value = auth.partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    return None


class AuthGate:
    """
    Outer ASGI gate: resolves credentials before routing and before the body is parsed.

    Default deny: every HTTP request not public needs either the admin token
    (ops face) or a valid login session (session face), including unknown
    paths. A valid session hangs its identity on scope["state"]["identity"].
    CORS preflight (OPTIONS) passes through to the CORS middleware.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return
        if (scope["method"], scope["path"]) in PUBLIC_REQUESTS or (
            scope["method"] == "GET"
            and any(pattern.match(scope["path"]) for pattern in PUBLIC_GET_PATTERNS)
        ):
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        try:
            if (scope["method"], scope["path"]) in OPS_REQUESTS:
                await require_admin_token(request)
            else:
                identity = verify_token(_bearer_token(request))
                scope.setdefault("state", {})["identity"] = identity
        except FluxCVException as exc:
            logger.warning(f"FluxCVException: {exc.message} ({scope['method']} {scope['path']})")
            response = JSONResponse(status_code=exc.status_code, content=exc.to_dict())
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
