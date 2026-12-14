"""
简历快照的服务层：保存、列表、读取（后续任务继续加修改、投递、同步、复制、删除）。

每个会写文件的方法，在 `build_structure` 返回之后用同一段同步代码完成"读文件、查找、检查状态、修改、写文件"，
中间没有 await；单进程 asyncio 下同一用户的写不会交错。读取只读快照文件，不读点库和档案。
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from app.database import Database
from app.exceptions import ResumeSnapshotException
from app.models import (
    ResumeCreateRequest,
    ResumeSnapshot,
    ResumeSummary,
    SnapshotJD,
)
from app.models.resume_snapshot import truncate_id
from app.modules.resume_snapshot.freeze import default_title, freeze_selection
from app.modules.resume_structure.service import build_structure

SCHEMA_VERSION = 1


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _empty(user_id: str) -> dict:
    return {"schema_version": SCHEMA_VERSION, "user_id": user_id, "resumes": {}}


def _load(user_id: str) -> dict:
    return Database.load_resumes(user_id) or _empty(user_id)


def _save(user_id: str, data: dict) -> None:
    Database.save_resumes(user_id, data)


def _not_found(resume_id: str) -> ResumeSnapshotException:
    return ResumeSnapshotException(
        message="Resume not found", code="RESUME_NOT_FOUND", status_code=404,
        details={"resume_id": truncate_id(resume_id)},
    )


def _summary(snapshot: ResumeSnapshot) -> ResumeSummary:
    return ResumeSummary(
        id=snapshot.id, title=snapshot.title, status=snapshot.status, scenario=snapshot.scenario,
        jd={"company": snapshot.jd.company, "position": snapshot.jd.position},
        applied_to=snapshot.applied_to, created_at=snapshot.created_at, updated_at=snapshot.updated_at,
    )


async def create(user_id: str, request: ResumeCreateRequest) -> ResumeSnapshot:
    """校验用户 id 和场景（经 build_structure）→ 校验并冻结选择 → 写入一份草稿。失败时不写任何文件。"""
    structure = await build_structure(user_id, request.scenario)
    modules = freeze_selection(structure, request.selection)
    # 以下到写文件之间没有 await
    data = _load(user_id)
    now = _now()
    snapshot = ResumeSnapshot(
        id=str(uuid.uuid4()),
        title=request.title or default_title(request.jd.company, request.jd.position),
        status="draft",
        scenario=structure.scenario,
        jd=SnapshotJD(company=request.jd.company, position=request.jd.position, text=request.jd.text),
        modules=modules,
        applied_to=None,
        created_at=now,
        updated_at=now,
    )
    data["resumes"][snapshot.id] = snapshot.model_dump(mode="json")
    _save(user_id, data)
    return snapshot


def list_resumes(user_id: str, status: Optional[str] = None) -> List[ResumeSummary]:
    """最新保存的在前（按文件里的插入顺序倒序）；可按状态筛选。只读。"""
    data = _load(user_id)
    summaries = [_summary(ResumeSnapshot(**record)) for record in reversed(list(data["resumes"].values()))]
    return [s for s in summaries if status is None or s.status == status]


def get(user_id: str, resume_id: str) -> ResumeSnapshot:
    record = _load(user_id)["resumes"].get(resume_id)
    if record is None:
        raise _not_found(resume_id)
    return ResumeSnapshot(**record)
