"""
Session-facing credit balance API route (change credits-billing).

Only uses the session identity resolved by AuthGate; clients cannot pass a
user_id. The router is mounted with the session dependency and the gate
rejects admin-token-only requests on this path.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.security import require_current_user
from app.services import credits

router = APIRouter()


@router.get("/balance")
async def get_credit_balance(
    identity: Dict[str, Any] = Depends(require_current_user),
):
    """当前会话账号余额；演示账号返回 exempt=true 且不创建钱包。"""
    return credits.get_balance(identity["user_id"])
