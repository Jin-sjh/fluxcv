"""运维面账号治理接口的请求模型（change account-governance）"""

from typing import Optional

from pydantic import BaseModel


class AdminAccountActionRequest(BaseModel):
    """治理动作请求：user_id 格式与 reason 长度由账号服务校验（422）"""

    user_id: str
    reason: Optional[str] = None
