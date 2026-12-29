"""运维积分调整接口请求模型（change credits-billing）"""

from pydantic import BaseModel, ConfigDict, StrictInt


class AdminCreditAdjustRequest(BaseModel):
    """积分调整请求：delta 为严格整数，禁止多余字段。"""

    model_config = ConfigDict(extra="forbid")

    user_id: str
    delta: StrictInt
    reason: str
