"""
Auth API Routes
账号与会话：注册、登录、登出与修改密码（change user-auth）

register/login are public. logout/change-password carry their own Bearer
session dependency (app/services/tokens.verify_token); the gateway session
gate for the remaining /api surface arrives with the double-gate task.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends, Header

from app.config import settings
from app.exceptions import InvalidCredentials
from app.models.auth import ChangePasswordRequest, LoginRequest, RegisterRequest
from app.services import accounts, tokens
from app.services.tokens import InvalidSession, require_secret

router = APIRouter()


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
async def register(request: RegisterRequest):
    """注册即登录：创建账号并直接签发会话（公开接口）"""
    require_secret()
    account = accounts.create_account(request.username, request.password)
    token = tokens.issue_token(account)
    return {"token": token, "user_id": account["user_id"], "username": account["username"]}


@router.post("/login")
async def login(request: LoginRequest):
    """凭据换会话；凭据错误与演示账号停用统一按 401 处理（公开接口）"""
    require_secret()
    account = accounts.find_account_by_username(request.username)
    if not accounts.verify_password(account, request.password):
        raise InvalidCredentials()
    if account["is_demo"] and not settings.FLUXCV_DEMO_ACCOUNT_ENABLED:
        raise InvalidCredentials()
    token = tokens.issue_token(account)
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
