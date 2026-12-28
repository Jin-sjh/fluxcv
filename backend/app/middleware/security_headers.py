"""Unified security response headers for every HTTP response.

Registered last on the FastAPI app so it is the outermost layer: the CORS
preflight, AuthGate 401/503 responses and all business payloads carry the
same headers. HSTS is only added for HTTPS requests (direct TLS or the
X-Forwarded-Proto value set by Caddy). Caddy adds the identical headers to
the statically served frontend (see deploy/caddy/Caddyfile).
"""

from __future__ import annotations

from typing import Awaitable, Callable, List, Tuple

Scope = dict
Message = dict
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'; "
    "worker-src 'self' blob:"
)

HSTS_VALUE = "max-age=31536000; includeSubDomains"

BASE_HEADERS: List[Tuple[str, str]] = [
    ("content-security-policy", CONTENT_SECURITY_POLICY),
    ("x-content-type-options", "nosniff"),
    ("x-frame-options", "DENY"),
    ("referrer-policy", "strict-origin-when-cross-origin"),
    (
        "permissions-policy",
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    ),
]


def _is_https(scope: Scope) -> bool:
    if scope.get("scheme") == "https":
        return True
    for name, value in scope.get("headers", []):
        if name.lower() == b"x-forwarded-proto":
            first = value.decode("latin-1").split(",")[0].strip().lower()
            return first == "https"
    return False


def security_headers_for_scope(scope: Scope) -> List[Tuple[str, str]]:
    """Headers every HTTP response must carry for this request scope."""
    headers = list(BASE_HEADERS)
    if _is_https(scope):
        headers.append(("strict-transport-security", HSTS_VALUE))
    return headers


class SecurityHeadersMiddleware:
    """Pure ASGI middleware adding security headers without duplicating existing ones."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = security_headers_for_scope(scope)

        async def send_with_headers(message: Message) -> None:
            if message.get("type") == "http.response.start":
                raw = list(message.get("headers", []))
                existing = {name.lower() for name, _ in raw}
                for name, value in headers:
                    key = name.lower().encode("latin-1")
                    if key not in existing:
                        raw.append((key, value.encode("latin-1")))
                        existing.add(key)
                message = {**message, "headers": raw}
            await send(message)

        await self.app(scope, receive, send_with_headers)
