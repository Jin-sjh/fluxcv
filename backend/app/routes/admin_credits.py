"""
Admin credit ops API routes (change credits-billing).

All three routes live on the ops face: AuthGate matches them in OPS_REQUESTS
and the router also declares require_admin_token. Routes receive the request,
delegate to app.services.credits and assemble the response; the service layer
validates input and returns credential-free views.
"""

from typing import Optional

from fastapi import APIRouter, Query

from app.models.credits import AdminCreditAdjustRequest
from app.services import credits

router = APIRouter()


@router.get("/credits")
async def list_credits():
    """积分账号列表：按创建时间倒序、user_id 升序，字段白名单"""
    return credits.list_credit_accounts()


@router.get("/credit-transactions")
async def list_credit_transactions(
    user_id: Optional[str] = None,
    limit: int = Query(
        default=credits.TRANSACTION_DEFAULT_LIMIT,
        ge=1,
        le=credits.TRANSACTION_MAX_LIMIT,
    ),
):
    """最近积分流水：按时间与 id 倒序，可按 user_id 过滤"""
    return credits.list_credit_transactions(user_id=user_id, limit=limit)


@router.post("/credits/adjust")
async def adjust_credits(body: AdminCreditAdjustRequest):
    """运维人工调整积分并写 admin_adjust 流水"""
    return credits.adjust_user_credits(body.user_id, body.delta, body.reason)
