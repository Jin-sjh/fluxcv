"""
Admin-token access control for the /api routes (change api-access-control).

Every /api route is protected by require_admin_token except the open routes
mounted on the public routers. Failures are raised as FluxCVException subclasses
and rendered by the app's exception handler; their log_level is "warning" so
unauthenticated probes do not log as errors.
"""

import hmac
import re
from typing import Optional

from fastapi import Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.exceptions import FluxCVException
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


# Requests that need no token: (method, path). Everything else is refused without a valid token.
PUBLIC_REQUESTS = {
    ("GET", "/health"),
    ("GET", "/api/health"),
    ("GET", "/api/tags/vocabulary"),
    ("GET", "/api/scenarios"),
    ("GET", "/docs"),
    ("GET", "/docs/oauth2-redirect"),
    ("GET", "/redoc"),
    ("GET", "/openapi.json"),
}

# Public GET patterns: only uploaded logo image URLs (random 32-hex names) skip the token.
PUBLIC_GET_PATTERNS = (
    re.compile(r"^/uploads/logos/[0-9a-f]{32}\.(?:png|jpg|webp|gif)$"),
)


class AdminTokenGate:
    """
    Outer ASGI gate: checks the admin token before routing and before the body is parsed.

    Default deny: every HTTP request not in PUBLIC_REQUESTS needs a valid token, including
    unknown paths. CORS preflight (OPTIONS) passes through to the CORS middleware. The route
    dependency (require_admin_token) is still attached to each router as well.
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
        try:
            await require_admin_token(Request(scope))
        except FluxCVException as exc:
            logger.warning(f"FluxCVException: {exc.message} ({scope['method']} {scope['path']})")
            response = JSONResponse(status_code=exc.status_code, content=exc.to_dict())
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
