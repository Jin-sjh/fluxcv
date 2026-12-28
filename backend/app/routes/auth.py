"""
Auth API Routes
账号与会话：注册、登录、登出与修改密码（change user-auth）

register/login are public. logout/change-password carry their own Bearer
session dependency (app/services/tokens.verify_token); the gateway session
gate for the remaining /api surface arrives with the double-gate task.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends, Header, Request

from app.config import settings
from app.exceptions import InvalidCredentials, RateLimited
from app.models.auth import ChangePasswordRequest, LoginRequest, RegisterRequest
from app.services import accounts, tokens
from app.services.rate_limit import login_limiter, register_limiter
from app.services.tokens import InvalidSession, require_secret

router = APIRouter()


def _client_ip(request: Request) -> str:
    """Peer address as restored by uvicorn --proxy-headers behind Caddy."""
    client = request.client
    return client.host if client and client.host else "unknown"


def _login_key(request: Request, username: str) -> tuple[str, str]:
    """Structured key: IPv6 addresses contain ':' so concatenation could collide."""
    return (_client_ip(request), username.lower())


def require_session(
    authorization: str = Header(default=None),
) -> Dict[str, Any]:
    """Resolve the Bearer session token into an identity dict (401 otherwise)."""
    token = None
    if isinstance(authorization, str):
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            token = value.strip()
    if token is None:
        raise InvalidSession()
    return tokens.verify_token(token)


@router.post("/register", status_code=201)
async def register(body: RegisterRequest, http_request: Request):
    """注册即登录：创建账号并直接签发会话（公开接口）"""
    require_secret()
    retry_after = register_limiter.acquire(
        ("register", _client_ip(http_request)),
        settings.FLUXCV_REGISTER_MAX_ATTEMPTS,
        settings.FLUXCV_REGISTER_WINDOW_SECONDS,
    )
    if retry_after:
        raise RateLimited(retry_after)
    account = accounts.create_account(body.username, body.password)
    token = tokens.issue_token(account)
    return {"token": token, "user_id": account["user_id"], "username": account["username"]}


@router.post("/login")
async def login(body: LoginRequest, http_request: Request):
    """凭据换会话；凭据错误与演示账号停用统一按 401 处理（公开接口）"""
    require_secret()
    key = _login_key(http_request, body.username)
    retry_after = login_limiter.retry_after(key)
    if retry_after:
        raise RateLimited(retry_after)
    account = accounts.find_account_by_username(body.username)
    if not accounts.verify_password(account, body.password):
        # The failing attempt itself stays 401; the next attempt is 429.
        login_limiter.record_failure(
            key,
            settings.FLUXCV_LOGIN_MAX_FAILURES,
            settings.FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS,
            settings.FLUXCV_LOGIN_LOCKOUT_SECONDS,
        )
        raise InvalidCredentials()
    if account["is_demo"] and not settings.FLUXCV_DEMO_ACCOUNT_ENABLED:
        login_limiter.record_failure(
            key,
            settings.FLUXCV_LOGIN_MAX_FAILURES,
            settings.FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS,
            settings.FLUXCV_LOGIN_LOCKOUT_SECONDS,
        )
        raise InvalidCredentials()
    token = tokens.issue_token(account)
    login_limiter.reset(key)
    return {"token": token, "user_id": account["user_id"], "username": account["username"]}


@router.post("/logout")
async def logout(identity: Dict[str, Any] = Depends(require_session)):
    """登出：把当前会话标识从有效会话列表移除"""
    accounts.remove_session(identity["username_lower"], identity["sid"])
    return {"success": True}


@router.post("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    identity: Dict[str, Any] = Depends(require_session),
):
    """修改密码：旧密码错返回 400；成功后全部旧会话立即失效"""
    account = accounts.find_account_by_username(identity["username_lower"])
    if not accounts.verify_password(account, request.old_password):
        raise InvalidCredentials("原密码不正确", status_code=400)
    accounts.set_password(identity["username_lower"], request.new_password)
    return {"success": True}
