"""
Admin account governance API routes (change account-governance).

All six routes live on the ops face: AuthGate matches them in OPS_REQUESTS
and the router also declares require_admin_token. Routes only receive the
request, delegate to app.services.accounts and assemble the response; the
service layer validates input and returns credential-free views.
"""

from fastapi import APIRouter, Query

from app.models.account_admin import AdminAccountActionRequest
from app.services import accounts

router = APIRouter()


@router.get("/accounts")
async def list_accounts():
    """账号列表：按创建时间倒序、user_id 升序，字段白名单"""
    items = accounts.list_accounts()
    return {"accounts": items, "total": len(items)}


@router.get("/account-events")
async def list_account_events(
    limit: int = Query(
        default=accounts.EVENT_DEFAULT_LIMIT,
        ge=1,
        le=accounts.EVENT_MAX_LIMIT,
    ),
):
    """最近治理事件：按时间与 id 倒序"""
    events = accounts.list_account_events(limit)
    return {"events": events, "count": len(events)}


@router.post("/accounts/disable")
async def disable_account(body: AdminAccountActionRequest):
    """停用账号并撤销全部会话"""
    return accounts.disable_account(body.user_id, body.reason)


@router.post("/accounts/enable")
async def enable_account(body: AdminAccountActionRequest):
    """解封账号（不恢复旧会话）"""
    return accounts.enable_account(body.user_id, body.reason)


@router.post("/accounts/revoke-sessions")
async def revoke_account_sessions(body: AdminAccountActionRequest):
    """撤销账号全部会话（保留密码与状态）"""
    return accounts.revoke_account_sessions(body.user_id, body.reason)


@router.post("/accounts/delete")
async def delete_account(body: AdminAccountActionRequest):
    """删除账号及其业务数据（演示账号禁删，事件保留）"""
    return accounts.delete_account(body.user_id, body.reason)
