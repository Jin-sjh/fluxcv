"""
Point Library Service
经历点库：项目与经历点的增删改查，以及人机共创的编辑规则

Every public method does one synchronous read-modify-write of the user's point library row,
with no await in between: under a single-process asyncio server, writes for one user never interleave.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from app.database import Database
from app.db.point_expressions import synthesize_default_expression
from app.exceptions import PointLibraryException
from app.modules.tag_vocabulary.migration import build_plan, fingerprint
from app.modules.tag_vocabulary.normalize import canonicalize, normalize_tags
from app.modules.tag_vocabulary.pending import (
    custom_tags,
    drop_point_pending,
    ensure_tag_state,
    set_point_pending,
)
from app.modules.tag_vocabulary.vocabulary import get_vocabulary, normalize_key
from app.models import (
    ExperiencePoint,
    PointCreate,
    PointUpdate,
    PointVersion,
    Project,
    ProjectCreate,
    ProjectUpdate,
    RollbackRequest,
    StatusChange,
)

SCHEMA_VERSION = 1

# D4：软参考方向集——只供建议渲染，不参与校验、不强制；归一命中时取此规范写法
REFERENCE_DIRECTIONS = ["AI 应用", "大模型·LLM", "前端·Web", "AI Infra", "后端·全栈", "数据·算法"]

# Content fields a write may change; status, source and version follow the rules below.
_CONTENT_FIELDS = ("project_id", "line", "tags", "metric")


def line_key(line: str) -> str:
    """Key for "the same line": whitespace folded, case ignored. Used to spot duplicate points."""
    return " ".join(line.casefold().split())


def _clean_expression_line(value: object) -> Optional[str]:
    """折叠表达描述：空白为空或超过 2000 字返回 None（与 resume-import clean_line 同限）。"""
    text = " ".join(str(value if value is not None else "").split())
    if not text or len(text) > 2000:
        return None
    return text


def _clean_expression_metric(value: object) -> Optional[str]:
    """折叠量化结果：空白为空或超过 100 字返回 None。"""
    text = " ".join(str(value if value is not None else "").split())
    if not text or len(text) > 100:
        return None
    return text


def _normalize_direction(direction: Optional[str], data: dict) -> Tuple[Optional[str], Optional[str]]:
    """方向归一（D4）：返回 (保存到表达上的值, 需记入待归位的原文或 None)。

    依次匹配软参考方向集（规范化写法，非强制）、标签词表/别名、用户自定义标签；
    都不命中时保留原文并记入待归位（MUST NOT 静默丢弃）。
    """
    if direction is None:
        return None, None
    text = " ".join(str(direction).split())
    if not text:
        return None, None
    key = normalize_key(text)
    for reference in REFERENCE_DIRECTIONS:
        if normalize_key(reference) == key:
            return reference, None
    resolved = canonicalize(text, get_vocabulary(), custom_tags(data))
    if resolved is not None:
        return resolved, None
    return text, text


_last_now: Optional[datetime] = None


def _now() -> datetime:
    global _last_now
    now = datetime.now(timezone.utc)
    if _last_now is not None and now <= _last_now:
        now = _last_now + timedelta(microseconds=1)
    _last_now = now
    return now


def _created_at_key(record: object) -> datetime:
    """Sort JSONB maps back into creation order (JSONB does not keep key order)."""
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


def _in_creation_order(items: object) -> dict:
    if not isinstance(items, dict):
        return {}
    return dict(sorted(items.items(), key=lambda item: _created_at_key(item[1])))


def _new_id() -> str:
    return str(uuid.uuid4())


def _empty_library(user_id: str) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "user_id": user_id,
        "projects": {},
        "points": {},
        "history": {},
    }


def _not_found(kind: str, item_id: str) -> PointLibraryException:
    return PointLibraryException(
        message=f"{kind.capitalize()} not found: {item_id}",
        code=f"{kind.upper()}_NOT_FOUND",
        status_code=404,
        details={f"{kind}_id": item_id},
    )


def _protected(point_id: str, reason: str) -> PointLibraryException:
    return PointLibraryException(
        message=f"Point {point_id} is protected ({reason})",
        code="POINT_PROTECTED",
        status_code=409,
        details={"point_id": point_id, "reason": reason},
    )


def _point_line_keys(stored: dict) -> set:
    """D5：一个点的全部表达 line_key 集合（任一表达命中即同一现有点）。"""
    keys = {line_key(stored.get("line") or "")}
    for expr in stored.get("expressions") or []:
        if isinstance(expr, dict) and expr.get("line"):
            keys.add(line_key(expr["line"]))
    return keys


class PointLibraryService:
    """Stateless: every call reads the user's library from storage."""

    # ------------------------------------------------------------ storage

    def _load(self, user_id: str) -> dict:
        data = Database.load_point_library(user_id) or _empty_library(user_id)
        # 旧经历迁移已移除：存量行里的迁移痕迹键在加载时丢弃，写回时收敛消失
        data.pop("migrated_experience_ids", None)
        ensure_tag_state(data)
        # JSONB canonicalises object keys; restore creation order for projects/points.
        data["projects"] = _in_creation_order(data.get("projects"))
        data["points"] = _in_creation_order(data.get("points"))
        return data

    @staticmethod
    def _normalize(data: dict, tags: List[str]) -> Tuple[List[str], List[str]]:
        """标签归一：返回 (保留的标签, 待归位的原始标签)。"""
        return normalize_tags(tags, get_vocabulary(), custom_tags(data))

    def _save(self, user_id: str, data: dict) -> None:
        Database.save_point_library(user_id, data)

    # ------------------------------------------------------------ read-only snapshot

    def snapshot(self, user_id: str) -> Tuple[List[Project], List[ExperiencePoint]]:
        """All projects and points of every status, in stored order, from a single read. Never writes."""
        data = self._load(user_id)
        projects = [Project(**p) for p in data["projects"].values()]
        points = [ExperiencePoint(**p) for p in data["points"].values()]
        return projects, points

    # ------------------------------------------------------------ projects

    def list_projects(self, user_id: str) -> List[Project]:
        data = self._load(user_id)
        return [Project(**p) for p in data["projects"].values()]

    def create_project(self, user_id: str, request: ProjectCreate) -> Project:
        data = self._load(user_id)
        project = self._add_project(data, request)
        self._save(user_id, data)
        return project

    def _add_project(self, data: dict, request: ProjectCreate) -> Project:
        now = _now()
        project = Project(
            id=_new_id(),
            created_at=now,
            updated_at=now,
            **request.model_dump(),
        )
        data["projects"][project.id] = project.model_dump(mode="json")
        return project

    def update_project(self, user_id: str, project_id: str, request: ProjectUpdate) -> Project:
        data = self._load(user_id)
        stored = data["projects"].get(project_id)
        if stored is None:
            raise _not_found("project", project_id)
        changes = request.model_dump(exclude_unset=True, exclude_none=True)
        project = Project(**{**stored, **changes, "updated_at": _now()})
        data["projects"][project_id] = project.model_dump(mode="json")
        self._save(user_id, data)
        return project

    def delete_project(self, user_id: str, project_id: str) -> None:
        data = self._load(user_id)
        if project_id not in data["projects"]:
            raise _not_found("project", project_id)
        if any(p["project_id"] == project_id for p in data["points"].values()):
            raise PointLibraryException(
                message=f"Project {project_id} still has points",
                code="PROJECT_NOT_EMPTY",
                status_code=409,
                details={"project_id": project_id},
            )
        del data["projects"][project_id]
        self._save(user_id, data)

    # ------------------------------------------------------------ points: read

    def list_points(
        self,
        user_id: str,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[ExperiencePoint]:
        points = [ExperiencePoint(**p) for p in self._load(user_id)["points"].values()]
        if status is None:
            points = [p for p in points if p.status != "archived"]
        else:
            points = [p for p in points if p.status == status]
        if project_id is not None:
            points = [p for p in points if p.project_id == project_id]
        tag = (tag or "").strip()
        if tag:
            wanted = self._normalize(self._load(user_id), [tag])[0]
            if not wanted:
                return []
            points = [p for p in points if wanted[0] in p.tags]
        return points

    def get_point(self, user_id: str, point_id: str) -> ExperiencePoint:
        return self._get(self._load(user_id), point_id)

    def _get(self, data: dict, point_id: str) -> ExperiencePoint:
        stored = data["points"].get(point_id)
        if stored is None:
            raise _not_found("point", point_id)
        return ExperiencePoint(**stored)

    def _require_project(self, data: dict, project_id: str) -> None:
        if project_id not in data["projects"]:
            raise _not_found("project", project_id)

    # ------------------------------------------------------------ points: write

    def _record(self, data: dict, point: ExperiencePoint, actor: str, action: str) -> ExperiencePoint:
        """Store the point and append its full snapshot to the history."""
        data["points"][point.id] = point.model_dump(mode="json")
        entry = PointVersion(version=point.version, snapshot=point, actor=actor, action=action, at=point.updated_at)
        data["history"].setdefault(point.id, []).append(entry.model_dump(mode="json"))
        return point

    def create_point(self, user_id: str, request: PointCreate) -> ExperiencePoint:
        data = self._load(user_id)
        point = self._add_point(data, request)
        self._save(user_id, data)
        return point

    def _add_point(self, data: dict, request: PointCreate, action: str = "create") -> ExperiencePoint:
        self._require_project(data, request.project_id)
        if request.actor == "ai":
            status, source = "suggested", "ai"
        else:
            status, source = request.status or "confirmed", "human"
        now = _now()
        kept, pending = self._normalize(data, request.tags)
        point = ExperiencePoint(
            id=_new_id(),
            project_id=request.project_id,
            line=request.line,
            tags=kept,
            metric=request.metric,
            status=status,
            source=source,
            version=1,
            updated_by=request.actor,
            created_at=now,
            updated_at=now,
        )
        self._record(data, point, request.actor, action)
        set_point_pending(data, point.id, pending)
        return point

    def add_suggested_points(
        self, user_id: str, requests: List[PointCreate]
    ) -> Tuple[List[ExperiencePoint], List[str]]:
        """Add AI-written points as suggestions in one read and one write: all of them or none.

        Requests that repeat a line already in the same project (any status, archived included)
        or an earlier request in this batch are skipped; their lines come back as the second value.
        Nothing is saved when nothing is left to add. Existing points are never touched.
        """
        if any(request.actor != "ai" for request in requests):
            raise ValueError("add_suggested_points only accepts actor='ai' requests")
        if not requests:
            return [], []
        data = self._load(user_id)
        seen = {(p["project_id"], k) for p in data["points"].values() for k in _point_line_keys(p)}
        created: List[ExperiencePoint] = []
        skipped: List[str] = []
        for request in requests:
            self._require_project(data, request.project_id)  # also covers a project deleted meanwhile
            key = (request.project_id, line_key(request.line))
            if key in seen:
                skipped.append(request.line)
                continue
            seen.add(key)
            created.append(self._add_point(data, request))
        if created:
            self._save(user_id, data)
        return created, skipped

    def add_import_points(
        self, user_id: str, project_id: str, items: List[dict]
    ) -> Tuple[List[ExperiencePoint], List[str]]:
        """Add user-confirmed import points as draft+ai in one read and one write.

        Each point: status='draft', source='ai', version=1, updated_by='human',
        history actor='human' with action='import'. Tags go through _normalize and
        pending tags are recorded. Deduplicates by (project_id, line_key) against
        every status (archived included) and within the batch. Existing points are
        never touched.
        """
        if not items:
            return [], []
        data = self._load(user_id)
        self._require_project(data, project_id)
        seen = {(p["project_id"], k) for p in data["points"].values() for k in _point_line_keys(p)}
        created: List[ExperiencePoint] = []
        skipped: List[str] = []
        for item in items:
            line = item["line"]
            key = (project_id, line_key(line))
            if key in seen:
                skipped.append(line)
                continue
            seen.add(key)
            now = _now()
            kept, pending = self._normalize(data, item.get("tags") or [])
            point = ExperiencePoint(
                id=_new_id(),
                project_id=project_id,
                line=line,
                tags=kept,
                metric=item.get("metric"),
                status="draft",
                source="ai",
                version=1,
                updated_by="human",
                created_at=now,
                updated_at=now,
            )
            self._record(data, point, "human", "import")
            set_point_pending(data, point.id, pending)
            created.append(point)
        if created:
            self._save(user_id, data)
        return created, skipped

    def _check_version(self, point: ExperiencePoint, expected_version: Optional[int]) -> None:
        if expected_version is not None and expected_version != point.version:
            raise PointLibraryException(
                message=f"Point {point.id} is at version {point.version}, not {expected_version}",
                code="VERSION_CONFLICT",
                status_code=409,
                details={"point_id": point.id, "current_version": point.version},
            )

    def _check_content_write(self, point: ExperiencePoint, actor: str) -> None:
        """Who may change a point's content (design decision 7)."""
        if point.status == "archived":
            raise _protected(point.id, "archived")
        if actor == "ai":
            if point.status == "locked":
                raise _protected(point.id, "locked")
            if point.source != "ai":
                raise _protected(point.id, "human_source")

    @staticmethod
    def _source_after_human_write(point: ExperiencePoint) -> str:
        return "ai_edited_by_human" if point.source == "ai" else point.source

    def _human_tag_edit(self, point: ExperiencePoint, tags: List[str]) -> ExperiencePoint:
        """人工改写标签：先把新标签同步到默认表达式，再走 ExperiencePoint(**payload) 标准重建，
        由镜像校验器回写点级 line/tags/metric（model_copy 不会触发校验器，不能直接用）。"""
        payload = point.model_dump()
        for expr in payload["expressions"]:
            if expr["is_default"]:
                expr["tags"] = tags
                break
        payload["tags"] = tags
        payload["source"] = self._source_after_human_write(point)
        payload["version"] = point.version + 1
        payload["updated_by"] = "human"
        payload["updated_at"] = _now()
        return ExperiencePoint(**payload)

    def update_point(self, user_id: str, point_id: str, request: PointUpdate) -> ExperiencePoint:
        data = self._load(user_id)
        point = self._get(data, point_id)
        self._check_version(point, request.expected_version)
        self._check_content_write(point, request.actor)
        changes = {k: v for k, v in request.model_dump(include=set(_CONTENT_FIELDS)).items()
                   if k in request.model_fields_set}
        if "project_id" in changes:
            if changes["project_id"] is None:
                del changes["project_id"]
            else:
                self._require_project(data, changes["project_id"])
        if changes.get("line", "") is None:
            del changes["line"]
        if "tags" in changes and changes["tags"] is None:
            del changes["tags"]
        if not changes:
            # Nothing to change: not a write, so no new version and no change of source.
            return point
        pending: Optional[List[str]] = None
        if "tags" in changes:
            changes["tags"], pending = self._normalize(data, changes["tags"])
        source = self._source_after_human_write(point) if request.actor == "human" else point.source
        payload = point.model_dump(mode="json")
        payload.update({
            **changes,
            "source": source,
            "version": point.version + 1,
            "updated_by": request.actor,
            "updated_at": _now(),
        })
        # D1：点级 line/tags/metric 的修改 = 修改默认表达。
        # 同步默认表达后经 ExperiencePoint 校验器重建，保证镜像一致（model_copy 不跑校验器）。
        expr_changes = {k: changes[k] for k in ("line", "tags", "metric") if k in changes}
        if expr_changes:
            payload["expressions"] = [
                {**e, **expr_changes, "source": source} if e.get("is_default") else e
                for e in payload.get("expressions") or []
            ]
        updated = ExperiencePoint(**payload)
        self._record(data, updated, request.actor, "update")
        if pending is not None:
            set_point_pending(data, point_id, pending)
        self._save(user_id, data)
        return updated

    def delete_point(self, user_id: str, point_id: str, actor: str) -> None:
        data = self._load(user_id)
        point = self._get(data, point_id)
        if actor != "human":
            raise _protected(point.id, "ai_not_allowed")
        del data["points"][point_id]
        data["history"].pop(point_id, None)
        drop_point_pending(data, point_id)
        self._save(user_id, data)

    # ------------------------------------------------------------ expressions

    def _locked_guard(self, point: ExperiencePoint) -> None:
        """表达式管理对 locked/archived 一律拒绝（人机同规），独立于 _check_content_write。"""
        if point.status == "archived":
            raise PointLibraryException(
                message=f"Point {point.id} is archived",
                code="POINT_LOCKED",
                status_code=409,
                details={"point_id": point.id, "reason": "archived"},
            )
        if point.status == "locked":
            raise PointLibraryException(
                message=f"Point {point.id} is locked",
                code="POINT_LOCKED",
                status_code=409,
                details={"point_id": point.id, "reason": "locked"},
            )

    def _rebuild_point(self, data: dict, point: ExperiencePoint, expressions: list, actor: str, action: str) -> ExperiencePoint:
        """用新的表达式列表经 ExperiencePoint 校验器重建点（镜像由校验器派生），记历史。"""
        payload = point.model_dump(mode="json")
        payload["expressions"] = expressions
        if actor == "human":
            payload["source"] = self._source_after_human_write(point)
        payload["version"] = point.version + 1
        payload["updated_by"] = actor
        payload["updated_at"] = _now()
        updated = ExperiencePoint(**payload)
        self._record(data, updated, actor, action)
        return updated

    def add_expression(self, user_id: str, point_id: str, expression: dict, actor: str) -> ExperiencePoint:
        """追加一条非默认表达（共存，永不替换）；version+1 并记含全部表达的历史快照。

        守卫（顺序）：point 404 → POINT_LOCKED（locked/archived 人机同规）→
        AI 写 human 来源点 → POINT_PROTECTED。
        表达内容来源：resume-import 确认更新传入 source="ai"（AI 内容、人工确认触发）；
        点库人工入口（HTTP）不传 source，按 actor 派生。tags 经标签归一、line/metric
        经清洗；方向经归一（软参考/词表内取规范写法，词表外保留原文并记入待归位清单）。
        """
        data = self._load(user_id)
        point = self._get(data, point_id)
        self._locked_guard(point)
        if actor == "ai":
            # 与 _check_content_write 同规：human 来源的点 AI 不可写
            if point.source != "ai":
                raise _protected(point.id, "human_source")
            if point.status not in ("draft", "confirmed", "suggested"):
                raise _protected(point.id, point.status)
        source = expression.get("source") or ("ai" if actor == "ai" else point.source)
        if source not in ("ai", "ai_edited_by_human", "human"):
            raise _protected(point.id, "human_source")
        now = _now()
        line = expression.get("line") or point.line
        cleaned_line = _clean_expression_line(line)
        if cleaned_line is None:
            raise PointLibraryException(
                message="Expression line must not be blank or exceed 2000 characters",
                code="INVALID_EXPRESSION",
                status_code=422,
                details={"point_id": point.id},
            )
        tags = list(expression.get("tags") or [])
        kept_tags, pending_tags = normalize_tags(tags, get_vocabulary(), custom_tags(data))
        metric = expression.get("metric")
        cleaned_metric = _clean_expression_metric(metric) if metric is not None else None
        stored_direction, pending_direction = _normalize_direction(expression.get("direction"), data)
        expr = {
            "id": expression.get("id") or _new_id(),
            "line": cleaned_line,
            "tags": kept_tags,
            "metric": cleaned_metric,
            "direction": stored_direction,
            "is_default": False,
            "source": source,
            "created_at": expression.get("created_at") or now,
        }
        if pending_tags:
            self._register_point_pending(data, point_id, pending_tags)
        pending_raw = pending_direction
        current = point.expressions or []
        updated = self._rebuild_point(data, point, [*current, expr], actor, "add")
        if pending_raw is not None:
            self._register_point_pending(data, point_id, [pending_raw])
        self._save(user_id, data)
        return updated

    def set_default_expression(self, user_id: str, point_id: str, expression_id: str, actor: str) -> ExperiencePoint:
        """切换默认表达（点级 line/tags/metric 镜像随之换）；对已是默认者也 version+1 记历史。"""
        data = self._load(user_id)
        point = self._get(data, point_id)
        self._locked_guard(point)
        expressions = [dict(e) for e in (point.expressions or [])]
        target = next((e for e in expressions if e["id"] == expression_id), None)
        if target is None:
            raise _not_found("expression", expression_id)
        for e in expressions:
            e["is_default"] = e["id"] == expression_id
        updated = self._rebuild_point(data, point, expressions, actor, "set_default")
        self._save(user_id, data)
        return updated

    def set_expression_direction(self, user_id: str, point_id: str, expression_id: str, direction: str, actor: str) -> ExperiencePoint:
        """为一条表达设置方向：词表内取规范化写法；词表外保留原文到表达上并记入待归位清单（MUST NOT 静默丢弃）。"""
        data = self._load(user_id)
        point = self._get(data, point_id)
        self._locked_guard(point)
        expressions = [dict(e) for e in (point.expressions or [])]
        target = next((e for e in expressions if e["id"] == expression_id), None)
        if target is None:
            raise _not_found("expression", expression_id)
        stored_direction, pending_direction = _normalize_direction(direction, data)
        target["direction"] = stored_direction
        updated = self._rebuild_point(data, point, expressions, actor, "set_direction")
        if pending_direction is not None:
            self._register_point_pending(data, point_id, [pending_direction])
        self._save(user_id, data)
        return updated

    def _register_point_pending(self, data: dict, point_id: str, raws: List[str]) -> None:
        """把新的待归位原文并入该点现有待归位记录（按原文去重，不静默丢弃）。"""
        existing = [
            entry["raw"]
            for entry in data.get("pending_tags", {}).values()
            if point_id in entry.get("point_ids", [])
        ]
        merged = list(existing)
        for raw in raws:
            if raw not in merged:
                merged.append(raw)
        set_point_pending(data, point_id, merged)

    def delete_expression(self, user_id: str, point_id: str, expression_id: str, actor: str) -> ExperiencePoint:
        """删除一条表达（仅经点库表达式管理）；AI 删除 → POINT_PROTECTED 先于 LAST_EXPRESSION。"""
        data = self._load(user_id)
        point = self._get(data, point_id)
        self._locked_guard(point)
        if actor != "human":
            raise _protected(point.id, "ai_not_allowed")
        expressions = [dict(e) for e in (point.expressions or [])]
        target = next((e for e in expressions if e["id"] == expression_id), None)
        if target is None:
            raise _not_found("expression", expression_id)
        if len(expressions) == 1:
            raise PointLibraryException(
                message=f"Point {point.id} keeps at least one expression",
                code="LAST_EXPRESSION",
                status_code=409,
                details={"point_id": point.id},
            )
        expressions = [e for e in expressions if e["id"] != expression_id]
        if target["is_default"]:
            # 提升新默认：created_at 最早，相同则 id 最小；点级镜像随校验器派生
            promote = min(expressions, key=lambda e: (_created_at_key(e), e["id"]))
            promote["is_default"] = True
        updated = self._rebuild_point(data, point, expressions, actor, "delete_expression")
        self._save(user_id, data)
        return updated

    # ------------------------------------------------------------ status, history, rollback

    # action -> (allowed start statuses, resulting status); restore uses archived_from instead
    _TRANSITIONS = {
        "confirm": ({"draft", "suggested"}, "confirmed"),
        "lock": ({"draft", "suggested", "confirmed"}, "locked"),
        "unlock": ({"locked"}, "confirmed"),
        "archive": ({"draft", "suggested", "confirmed", "locked"}, "archived"),
        "restore": ({"archived"}, None),
    }

    def change_status(self, user_id: str, point_id: str, request: StatusChange) -> ExperiencePoint:
        data = self._load(user_id)
        point = self._get(data, point_id)
        if request.actor != "human":
            raise _protected(point.id, "ai_not_allowed")
        self._check_version(point, request.expected_version)
        allowed, target = self._TRANSITIONS[request.action]
        if point.status not in allowed:
            raise PointLibraryException(
                message=f"Cannot {request.action} a point in status {point.status}",
                code="INVALID_STATUS_TRANSITION",
                status_code=409,
                details={"point_id": point.id, "status": point.status, "action": request.action},
            )
        changes = {"status": target, "archived_from": None}
        if request.action == "archive":
            changes["archived_from"] = point.status
        elif request.action == "restore":
            changes["status"] = point.archived_from or "confirmed"
        updated = point.model_copy(update={
            **changes,
            "version": point.version + 1,
            "updated_by": "human",
            "updated_at": _now(),
        })
        self._record(data, updated, "human", request.action)
        if request.action == "archive":
            drop_point_pending(data, point_id)
        self._save(user_id, data)
        return updated

    def get_history(self, user_id: str, point_id: str) -> List[PointVersion]:
        """历史版本列表；旧形状快照（无 `expressions` 键）读取时按 D6 合成默认表达（D7）。"""
        data = self._load(user_id)
        self._get(data, point_id)
        out: List[PointVersion] = []
        for h in data["history"].get(point_id, []):
            snapshot_raw = h.get("snapshot") or {}
            if isinstance(snapshot_raw, dict) and "expressions" not in snapshot_raw:
                # 旧形状快照（无 `expressions` 键）：按 D6 助手合成默认表达，
                # direction 为空、source 取该点来源（快照的 source 即当时点来源）
                synthesized = synthesize_default_expression(
                    snapshot_raw.get("line"),
                    snapshot_raw.get("tags") or [],
                    snapshot_raw.get("metric"),
                )
                synthesized["source"] = snapshot_raw.get("source") or "human"
                if snapshot_raw.get("created_at"):
                    synthesized["created_at"] = snapshot_raw["created_at"]
                h = {
                    **h,
                    "snapshot": {**snapshot_raw, "expressions": [synthesized]},
                }
            out.append(PointVersion(**h))
        return out

    def rollback(self, user_id: str, point_id: str, request: RollbackRequest) -> ExperiencePoint:
        data = self._load(user_id)
        point = self._get(data, point_id)
        if request.actor != "human":
            raise _protected(point.id, "ai_not_allowed")
        self._check_version(point, request.expected_version)
        if point.status == "archived":
            raise _protected(point.id, "archived")
        target_raw = next(
            (h for h in data["history"].get(point_id, []) if h.get("version") == request.version),
            None,
        )
        if target_raw is None:
            raise PointLibraryException(
                message=f"Point {point_id} has no version {request.version}",
                code="VERSION_NOT_FOUND",
                status_code=404,
                details={"point_id": point_id, "version": request.version},
            )
        target = PointVersion(**target_raw)
        self._require_project(data, target.snapshot.project_id)
        content = {field: getattr(target.snapshot, field) for field in _CONTENT_FIELDS}
        content["tags"], pending = self._normalize(data, content["tags"])
        source = self._source_after_human_write(point)
        payload = point.model_dump(mode="json")
        payload.update({
            **content,
            "source": source,
            "version": point.version + 1,
            "updated_by": "human",
            "updated_at": _now(),
        })
        # D7：回滚按原始快照形状分流——含 `expressions` 键的快照直接采用全部表达；
        # 旧形状快照（无 `expressions` 键）经 D6 助手合成唯一默认表达。
        if "expressions" in (target_raw.get("snapshot") or {}):
            payload["expressions"] = target_raw["snapshot"]["expressions"]
        else:
            payload["expressions"] = None  # 经模型校验器按 D6 合成默认表达
        # 既有契约：回滚仍归一历史标签——默认表达 tags 覆写为归一后的 content["tags"]，
        # 待归位记录照常写入（D1：点级镜像由校验器从默认表达派生，二者保持一致）。
        if payload["expressions"]:
            for e in payload["expressions"]:
                if e.get("is_default"):
                    e["tags"] = content["tags"]
                    break
        updated = ExperiencePoint(**payload)
        self._record(data, updated, "human", "rollback")
        set_point_pending(data, point_id, pending)
        self._save(user_id, data)
        return updated

    # ------------------------------------------------------------ tags

    def get_tag_state(self, user_id: str) -> dict:
        """用户的自定义标签与待归位清单（只读）。"""
        data = self._load(user_id)
        custom = [{"name": name, "domain": domain} for name, domain in custom_tags(data).items()]
        pending = [
            {"raw": entry["raw"], "point_count": len(entry["point_ids"])}
            for entry in data["pending_tags"].values()
        ]
        return {"custom": custom, "pending": pending}

    def add_custom_tag(self, user_id: str, name: str, domain: str) -> dict:
        """新增自定义标签。已存在同名（同能力域）时幂等返回；能力域不同则冲突。"""
        vocab = get_vocabulary()
        if vocab.domain_name(domain) is None:
            raise PointLibraryException(
                message=f"Unknown domain: {domain}",
                code="UNKNOWN_DOMAIN",
                status_code=422,
                details={"domain": domain},
            )
        if vocab.canonical(name) is not None:
            raise PointLibraryException(
                message=f"Tag {name} already exists in the vocabulary",
                code="TAG_CONFLICT",
                status_code=409,
                details={"name": name},
            )
        data = self._load(user_id)
        key = normalize_key(name)
        for existing, existing_domain in custom_tags(data).items():
            if normalize_key(existing) == key:
                if existing_domain != domain:
                    raise PointLibraryException(
                        message=f"Custom tag {existing} already exists in domain {existing_domain}",
                        code="TAG_CONFLICT",
                        status_code=409,
                        details={"name": existing, "domain": existing_domain},
                    )
                return {"name": existing, "domain": existing_domain}
        data["custom_tags"][name] = domain
        self._save(user_id, data)
        # 同名的待归位记录随之归入这个自定义标签
        if key in data["pending_tags"]:
            self.resolve_pending_tag(user_id, name, name)
        return {"name": name, "domain": domain}

    def resolve_pending_tag(self, user_id: str, raw: str, target: str) -> None:
        """把待归位的原始标签归入目标标签：关联点加上目标标签、版本加 1、记历史，再删除待归位记录。
        已归档或已删除的关联点跳过。"""
        data = self._load(user_id)
        key = normalize_key(raw)
        entry = data["pending_tags"].get(key)
        if entry is None:
            raise PointLibraryException(
                message=f"Pending tag not found: {raw}",
                code="PENDING_NOT_FOUND",
                status_code=404,
                details={"raw": raw},
            )
        resolved = canonicalize(target, get_vocabulary(), custom_tags(data))
        if resolved is None:
            raise PointLibraryException(
                message=f"Unknown target tag: {target}",
                code="UNKNOWN_TAG",
                status_code=422,
                details={"target": target},
            )
        for point_id in list(entry["point_ids"]):
            stored = data["points"].get(point_id)
            if stored is None:
                continue
            point = ExperiencePoint(**stored)
            if point.status == "archived" or resolved in point.tags:
                continue
            updated = self._human_tag_edit(point, [*point.tags, resolved])
            self._record(data, updated, "human", "tag_resolve")
        del data["pending_tags"][key]
        self._save(user_id, data)

    def preview_tag_migration(self, user_id: str) -> dict:
        """迁移计划与指纹（只读，不写任何数据）。"""
        data = self._load(user_id)
        plan = build_plan(data, get_vocabulary(), custom_tags(data))
        return {"fingerprint": fingerprint(data), **plan}

    def confirm_tag_migration(self, user_id: str, expected_fingerprint: str) -> dict:
        """按预览的计划迁移：指纹不一致返回 STALE_PLAN；先备份，备份失败则不写入；再逐点写入并记历史。"""
        data = self._load(user_id)
        if fingerprint(data) != expected_fingerprint:
            raise PointLibraryException(
                message="The point library changed after the preview; preview again",
                code="STALE_PLAN",
                status_code=409,
            )
        plan = build_plan(data, get_vocabulary(), custom_tags(data))
        if not plan["mapped"] and not plan["pending"]:
            return {"migrated_points": 0, "pending_tags": 0, "backup": None}
        try:
            backup = Database.backup_point_library(user_id)
        except OSError as exc:
            raise PointLibraryException(
                message="Backup before tag migration failed; nothing was changed",
                code="BACKUP_FAILED",
                status_code=500,
                details={"reason": type(exc).__name__},
            ) from exc
        raws_by_point: Dict[str, List[str]] = {}
        for entry in plan["pending"]:
            for point_id in entry["point_ids"]:
                raws_by_point.setdefault(point_id, []).append(entry["raw"])
        for change in plan["mapped"]:
            point = ExperiencePoint(**data["points"][change["point_id"]])
            updated = self._human_tag_edit(point, change["to"])
            self._record(data, updated, "human", "tag_migration")
            set_point_pending(data, point.id, raws_by_point.get(point.id, []))
        self._save(user_id, data)
        return {
            "migrated_points": len(plan["mapped"]),
            "pending_tags": len(plan["pending"]),
            "backup": backup,
        }
