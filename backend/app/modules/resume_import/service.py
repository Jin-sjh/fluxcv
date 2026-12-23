"""
Resume import service layer.

save_source: creates a draft snapshot with the given text as markup.
"""

from typing import Optional

from app.models.base import ScenarioKey
from app.models.resume_import import ImportSourceRequest
from app.models.resume_snapshot import ResumeCreateRequest, ResumeSnapshot
from app.modules.resume_snapshot import service as snapshot_service
from app.utils import get_logger

logger = get_logger(__name__)


async def save_source(user_id: str, request: ImportSourceRequest) -> ResumeSnapshot:
    """保存原文为草稿快照。

    1. 校验 text 非空（Pydantic min_length 已保证）
    2. 校验 title 去空白后 ≤ 100（Pydantic max_length 已保证）
    3. 调用 snapshot create（内部经 build_structure 解析 scenario 回退）
    4. 立即调用 save_source 设置 markup（无 await 间隔）
    """
    title = request.title.strip() if request.title else None
    scenario: Optional[ScenarioKey] = request.scenario

    create_req = ResumeCreateRequest(
        title=title,
        scenario=scenario,
        jd=None,
        selection=[],
    )
    snapshot = await snapshot_service.create(user_id, create_req)
    snapshot_service.save_source(user_id, snapshot.id, request.text)

    logger.info(
        "import source saved: user_id=%s resume_id=%s text_len=%d",
        user_id, snapshot.id, len(request.text),
    )
    return snapshot_service.get(user_id, snapshot.id)
