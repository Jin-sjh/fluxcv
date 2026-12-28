"""
简历快照的服务层：保存、列表、读取（后续任务继续加修改、投递、同步、复制、删除）。

每个会写数据的方法，在 `build_structure` 返回之后用同一段同步代码完成"读行、查找、检查状态、修改、写行"，
中间没有 await；单进程 asyncio 下同一用户的写不会交错。读取只读快照行，不读点库和档案。
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.database import Database
from app.exceptions import ResumeSnapshotException
from app.models import (
    AppliedRecord,
    ResumeCreateRequest,
    ResumeSnapshot,
    ResumeSummary,
    ResumeSyncResult,
    ResumeUpdateRequest,
    SnapshotJD,
    SubmitRequest,
)
from app.models.resume_snapshot import TITLE_MAX_CHARS, truncate_id
from app.models.resume_structure import EXPERIENCE_MODULES
from app.modules.resume_snapshot.freeze import default_title, freeze_selection, refresh
from app.modules.resume_structure.service import build_structure

SCHEMA_VERSION = 1


_last_now: Optional[datetime] = None


def _now() -> datetime:
    global _last_now
    now = datetime.now(timezone.utc)
    if _last_now is not None and now <= _last_now:
        now = _last_now + timedelta(microseconds=1)
    _last_now = now
    return now


def _created_at_key(record: object) -> datetime:
    raw = record.get("created_at") if isinstance(record, dict) else None
    if isinstance(raw, datetime):
        value = raw
    elif isinstance(raw, str):
        try:
            value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)
    else:
        return datetime.min.replace(tzinfo=timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


def _empty(user_id: str) -> dict:
    return {"schema_version": SCHEMA_VERSION, "user_id": user_id, "resumes": {}}


def _load(user_id: str) -> dict:
    data = Database.load_resumes(user_id)
    # A malformed stored row (e.g. a top-level []) must fail loudly, not be read as "empty" and overwritten on the next write.
    return _empty(user_id) if data is None else data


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
    """校验用户 id 和场景（经 build_structure）→ 校验并冻结选择 → 写入一份草稿。失败时不写入任何内容。"""
    structure = await build_structure(user_id, request.scenario)
    modules = freeze_selection(structure, request.selection)
    # 以下到写数据库之间没有 await
    data = _load(user_id)
    now = _now()
    # jd 可省略（决定 E）：省略时岗位与 JD 文本显式为空，不访问 None 的属性
    company, position, text = (
        (request.jd.company, request.jd.position, request.jd.text) if request.jd else ("", "", "")
    )
    snapshot = ResumeSnapshot(
        id=str(uuid.uuid4()),
        title=request.title or default_title(company, position),
        status="draft",
        scenario=structure.scenario,
        jd=SnapshotJD(company=company, position=position, text=text),
        modules=modules,
        applied_to=None,
        created_at=now,
        updated_at=now,
    )
    data["resumes"][snapshot.id] = snapshot.model_dump(mode="json")
    _save(user_id, data)
    return snapshot


def list_resumes(user_id: str, status: Optional[str] = None) -> List[ResumeSummary]:
    """最新保存的在前（按 created_at 倒序）；可按状态筛选。只读。"""
    data = _load(user_id)
    # JSONB canonicalises object keys, so order by creation time (newest first)
    # instead of relying on map insertion order.
    records = sorted(
        data["resumes"].values(),
        key=_created_at_key,
        reverse=True,
    )
    summaries = [_summary(ResumeSnapshot(**record)) for record in records]
    return [s for s in summaries if status is None or s.status == status]


def get(user_id: str, resume_id: str) -> ResumeSnapshot:
    record = _load(user_id)["resumes"].get(resume_id)
    if record is None:
        raise _not_found(resume_id)
    return ResumeSnapshot(**record)


def _conflict(status: str, action: str) -> ResumeSnapshotException:
    return ResumeSnapshotException(
        message=f"Cannot {action} a resume in status {status}", code="RESUME_STATUS_CONFLICT", status_code=409,
        details={"status": status, "action": action},
    )


def _transition(user_id: str, resume_id: str, action: str, allowed: tuple, change) -> ResumeSnapshot:
    """读行、查找、检查状态、修改、写行在同一段同步代码里完成。change(snapshot) 返回是否有改动。"""
    data = _load(user_id)
    record = data["resumes"].get(resume_id)
    if record is None:
        raise _not_found(resume_id)
    snapshot = ResumeSnapshot(**record)
    if snapshot.status not in allowed:
        raise _conflict(snapshot.status, action)
    if change(snapshot):
        snapshot.updated_at = _now()
        data["resumes"][resume_id] = snapshot.model_dump(mode="json")
        _save(user_id, data)
    return snapshot


def update(user_id: str, resume_id: str, request: ResumeUpdateRequest) -> ResumeSnapshot:
    """只改标题、JD 和场景，只限草稿；只改请求里给出的字段，不重算标题。

    场景只限空白草稿（没有任何经历模块）：改场景不重算 modules、不清空 markup。
    """
    def change(snapshot: ResumeSnapshot) -> bool:
        changed = False
        if request.title is not None:
            snapshot.title, changed = request.title, True
        if request.jd is not None:
            for name in ("company", "position", "text"):
                value = getattr(request.jd, name)
                if value is not None:
                    setattr(snapshot.jd, name, value)
                    changed = True
        if request.scenario is not None and request.scenario != snapshot.scenario:
            if any(module.key in EXPERIENCE_MODULES for module in snapshot.modules):
                raise ResumeSnapshotException(
                    message="Only a blank draft can change its scenario",
                    code="SCENARIO_NOT_CHANGEABLE", status_code=409,
                    details={"status": snapshot.status, "action": "scenario", "reason": "has_selection"},
                )
            snapshot.scenario, changed = request.scenario, True
        return changed

    return _transition(user_id, resume_id, "update", ("draft",), change)


def save_source(user_id: str, resume_id: str, content: str) -> ResumeSnapshot:
    """保存草稿源码到 `markup`；不动 `modules`、点库和档案。"""
    def change(snapshot: ResumeSnapshot) -> bool:
        snapshot.markup = content
        return True

    return _transition(user_id, resume_id, "source", ("draft",), change)


def submit(user_id: str, resume_id: str, request: SubmitRequest) -> ResumeSnapshot:
    def change(snapshot: ResumeSnapshot) -> bool:
        company = request.company or snapshot.jd.company
        position = request.position or snapshot.jd.position
        if not company or not position:
            raise ResumeSnapshotException(
                message="Company and position are required to record an application",
                code="APPLICATION_INCOMPLETE", status_code=422,
                details={"missing": [n for n, v in (("company", company), ("position", position)) if not v]},
            )
        applied_at = request.applied_at or _now()
        if applied_at.tzinfo is None:
            applied_at = applied_at.replace(tzinfo=timezone.utc)
        snapshot.applied_to = AppliedRecord(
            company=company, position=position, applied_at=applied_at, channel=request.channel)
        snapshot.status = "submitted"
        return True

    return _transition(user_id, resume_id, "submit", ("draft",), change)


def archive(user_id: str, resume_id: str) -> ResumeSnapshot:
    def change(snapshot: ResumeSnapshot) -> bool:
        snapshot.status = "archived"
        return True

    return _transition(user_id, resume_id, "archive", ("draft", "submitted"), change)


async def sync(user_id: str, resume_id: str) -> ResumeSyncResult:
    """把草稿里已选的点刷新成点库最新。不重新选择、不调用 LLM。

    await 之前只做早期检查（让不存在的简历、非草稿尽早报错）；真正的状态检查和写入在 await 之后同一段同步代码里，
    所以并发的投递、淘汰不会被覆盖。
    """
    early = get(user_id, resume_id)
    if early.status != "draft":
        raise _conflict(early.status, "sync")
    structure = await build_structure(user_id, early.scenario)
    result = {}

    def change(snapshot: ResumeSnapshot) -> bool:
        modules, unsynced, dropped = refresh(snapshot.modules, structure)
        snapshot.modules = modules
        snapshot.markup = None  # 源码是人工覆盖；同步后重新由最新模块生成
        result["unsynced"], result["dropped"] = unsynced, dropped
        return True

    snapshot = _transition(user_id, resume_id, "sync", ("draft",), change)
    return ResumeSyncResult(resume=snapshot, unsynced_points=result["unsynced"], dropped_modules=result["dropped"])


COPY_SUFFIX = "（副本）"


def copy(user_id: str, resume_id: str) -> ResumeSnapshot:
    """任何状态都可以复制：新 id、草稿、没有投递记录；原简历不变。"""
    data = _load(user_id)
    record = data["resumes"].get(resume_id)
    if record is None:
        raise _not_found(resume_id)
    original = ResumeSnapshot(**record)
    now = _now()
    new = original.model_copy(deep=True)
    new.id = str(uuid.uuid4())
    new.title = original.title[: TITLE_MAX_CHARS - len(COPY_SUFFIX)] + COPY_SUFFIX
    new.status = "draft"
    new.applied_to = None
    new.created_at = new.updated_at = now
    data["resumes"][new.id] = new.model_dump(mode="json")
    _save(user_id, data)
    return new


def delete(user_id: str, resume_id: str) -> None:
    """任何状态都可以删除，不可恢复。"""
    data = _load(user_id)
    if resume_id not in data["resumes"]:
        raise _not_found(resume_id)
    del data["resumes"][resume_id]
    _save(user_id, data)
