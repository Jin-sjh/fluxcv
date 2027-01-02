"""
Resume import service layer.

save_source: creates a draft snapshot with the given text as markup (task 1.2).
extract_experience: read-only LLM extraction with deterministic cleaning and
duplicate matching; returns no suggested updates.
analyze_suggested_updates: background suggestions for existing points, validated
against the latest point-library snapshot.
"""

from typing import Dict, List, Optional

from app.exceptions import FluxCVException, ResumeImportException
from app.models.base import ScenarioKey
from app.models.point import PointCreate, ProjectCreate
from app.models.resume_import import (
    IMPORT_EXTRACT_MAX_CHARS,
    IMPORT_LINE_MAX_CHARS,
    IMPORT_METRIC_MAX_CHARS,
    IMPORT_POINTS_PER_PROJECT_MAX,
    IMPORT_PROJECTS_MAX,
    IMPORT_TAGS_MAX,
    IMPORT_TAG_MAX_CHARS,
    ImportCommitRequest,
    ImportCommitResult,
    ImportCreatedProject,
    ImportExtraction,
    ImportExtractRequest,
    ImportFailedItem,
    ImportPointCandidate,
    ImportPointDuplicate,
    ImportProjectCandidate,
    ImportProjectMatch,
    ImportProjectMatchCandidate,
    ImportProfileCandidates,
    ImportSkippedPoint,
    ImportSourceRequest,
    LLMResumeImport,
    LLMResumeImportSuggestions,
    SuggestedUpdate,
    SuggestedUpdateNew,
    SuggestedUpdateOld,
)
from app.models.resume_snapshot import ResumeCreateRequest, ResumeSnapshot
from app.modules.point_library.service import PointLibraryService, line_key
from app.modules.resume_import import cleaning, matching, prompts
from app.modules.resume_snapshot import service as snapshot_service
from app.services import llm_gateway, llm_redact
from app.services.llm_gateway import GatewayError
from app.utils import get_logger

logger = get_logger(__name__)


def _failed(reason: str) -> ResumeImportException:
    return ResumeImportException(
        message="经历抽取失败，请稍后重试",
        code="LLM_FAILED",
        status_code=502,
        details={"reason": reason},
    )


def _not_configured() -> ResumeImportException:
    return ResumeImportException(
        message="未配置模型，无法抽取经历",
        code="LLM_NOT_CONFIGURED",
        status_code=503,
    )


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


def validate_extract_text(text: str) -> None:
    """Shared text validation for main extraction and suggestion task creation."""
    stripped = text.strip()
    if not stripped:
        raise ResumeImportException(
            message="请求参数无效，请检查输入内容",
            code="INVALID_IMPORT_INPUT",
            status_code=422,
        )
    if len(stripped) > IMPORT_EXTRACT_MAX_CHARS:
        raise ResumeImportException(
            message="原文超过 30000 字，暂不支持自动抽取，仍可保存为快照",
            code="TEXT_TOO_LONG",
            status_code=422,
        )


async def extract_experience(user_id: str, request: ImportExtractRequest) -> ImportExtraction:
    """只读抽取经历类段落，返回项目/点候选、去重标注与档案候选；建议固定为空。"""
    text = request.text
    validate_extract_text(text)

    projects, points = PointLibraryService().snapshot(user_id)
    messages = prompts.build_messages(text)

    try:
        draft = await llm_gateway.structured(
            "resume_import", LLMResumeImport, messages, user_id=user_id
        )
    except GatewayError as exc:
        if exc.kind == "not_configured":
            raise _not_configured()
        logger.warning("import extract-experience failed: user_id=%s reason=%s", user_id, exc.kind)
        raise _failed(exc.kind)
    except FluxCVException:
        raise
    except Exception as exc:
        logger.error("import extract-experience failed: user_id=%s error=%s", user_id, llm_redact.redact(str(exc)))
        raise _failed("upstream_error")

    cleaned_projects = cleaning.clean_projects(draft.projects)

    candidates: List[ImportProjectCandidate] = []
    batch_point_lines: Dict[str, set] = {}
    for idx, cp in enumerate(cleaned_projects):
        client_key = f"p{idx}"
        match = matching.match_project(cp, projects)
        match_candidates = [
            ImportProjectMatchCandidate(
                project_id=c["project_id"], name=c["name"],
                organization=c["organization"], role=c["role"], time=c["time"],
                kind=c["kind"], reasons=c["reasons"],
            )
            for c in match["candidates"]
        ]
        target_project_id = match_candidates[0].project_id if match["kind"] == "existing" else None
        target_points = points if target_project_id else []
        seen = batch_point_lines.setdefault(target_project_id or client_key, set())
        point_candidates: List[ImportPointCandidate] = []
        for pidx, pp in enumerate(cp["points"]):
            dup = matching.match_point(pp, target_project_id or "", target_points, seen_in_batch=seen)
            seen.add(matching.norm(pp["line"]))
            point_candidates.append(ImportPointCandidate(
                client_key=f"{client_key}-pt{pidx}",
                line=pp["line"], tags=pp["tags"], metric=pp["metric"],
                duplicate=ImportPointDuplicate(**dup),
            ))
        candidates.append(ImportProjectCandidate(
            client_key=client_key,
            name=cp["name"], organization=cp["organization"], role=cp["role"],
            time=cp["time"], type=cp["type"],
            match=ImportProjectMatch(kind=match["kind"], candidates=match_candidates),
            points=point_candidates,
        ))

    result = ImportExtraction(projects=candidates, suggested_updates=[])
    cleaned_profile = cleaning.clean_profile(draft.profile)
    if cleaned_profile is not None:
        result.profile_candidates = ImportProfileCandidates(**cleaned_profile)
    return result


async def analyze_suggested_updates(user_id: str, text: str) -> List[SuggestedUpdate]:
    """后台建议任务：只把简历原文与精简可建议点送模，按返回时最新快照校验。"""
    projects, points = PointLibraryService().snapshot(user_id)
    eligible_points = [p for p in points if matching.is_suggestable_point(p)]
    if not eligible_points:
        return []

    payload = [
        {"point_id": p.id, "line": p.line, "tags": p.tags, "metric": p.metric}
        for p in eligible_points
    ]
    messages = prompts.build_suggestion_messages(text, payload)
    draft = await llm_gateway.structured(
        "resume_import_suggestions",
        LLMResumeImportSuggestions,
        messages,
        user_id=user_id,
    )

    fresh_projects, fresh_points = PointLibraryService().snapshot(user_id)
    project_names = {p.id: p.name for p in fresh_projects}
    suggested: List[SuggestedUpdate] = []
    for raw in draft.suggested_updates:
        if not isinstance(raw, dict):
            continue
        res = matching.eligible_suggested_update(raw, fresh_points, project_names)
        if res is None:
            continue
        suggested.append(SuggestedUpdate(
            point_id=res["point_id"],
            project_id=res["project_id"],
            project_name=res["project_name"],
            old=SuggestedUpdateOld(**res["old"]),
            new=SuggestedUpdateNew(**res["new"]),
            expected_version=res["expected_version"],
        ))
    return suggested


def _resume_exists(user_id: str, resume_id: str) -> bool:
    try:
        snapshot_service.get(user_id, resume_id)
        return True
    except Exception:
        return False


def _validate_point_item(item) -> Optional[str]:
    """Return an invalid_input reason or None if the point decision is valid."""
    line = cleaning.clean_line(item.line)
    if line is None:
        return "点内容不能为空或超过 2000 字"
    tags = cleaning.clean_tags(item.tags)
    if len(item.tags) > IMPORT_TAGS_MAX or any(len(cleaning.clean_text(t)) > IMPORT_TAG_MAX_CHARS for t in item.tags):
        return "标签格式无效"
    if item.metric is not None and len(cleaning.clean_text(item.metric)) > IMPORT_METRIC_MAX_CHARS:
        return "量化结果格式无效"
    return None


def _project_equal(a: dict, b: dict) -> bool:
    """Strict equality on normalized name/organization/role/time for retry reuse."""
    return all(
        matching.norm(a.get(k, "")) == matching.norm(b.get(k, ""))
        for k in ("name", "organization", "role", "time")
    )


async def commit(user_id: str, request: ImportCommitRequest) -> ImportCommitResult:
    """用户确认写入点库：新建、并入、跳过与重试对账。"""
    if not _resume_exists(user_id, request.resume_id):
        raise ResumeImportException(
            message="简历快照不存在",
            code="RESUME_NOT_FOUND",
            status_code=404,
        )

    svc = PointLibraryService()
    projects, _ = svc.snapshot(user_id)
    project_by_id = {p.id: p for p in projects}

    result = ImportCommitResult(resume_id=request.resume_id)
    new_project_count = 0

    def process_project(decision, target_project_id: str):
        """Process a merge or new project's points into target_project_id."""
        import_items = [p for p in decision.points if p.action == "import"]
        if len(import_items) > IMPORT_POINTS_PER_PROJECT_MAX:
            result.failed_items.append(ImportFailedItem(
                client_key=decision.client_key, reason="invalid_input",
                message="单项目导入点数超过上限",
            ))
            return
        valid_items = []
        for pt in import_items:
            err = _validate_point_item(pt)
            if err is not None:
                result.failed_items.append(ImportFailedItem(
                    client_key=pt.client_key, reason="invalid_input", message=err,
                ))
            else:
                valid_items.append({
                    "line": cleaning.clean_line(pt.line),
                    "tags": cleaning.clean_tags(pt.tags),
                    "metric": cleaning.clean_metric(pt.metric),
                })
        if not valid_items:
            return
        created, skipped = svc.add_import_points(user_id, target_project_id, valid_items)
        result.created_points.extend(created)
        for line in skipped:
            result.skipped_points.append(ImportSkippedPoint(
                client_key=decision.client_key, project_id=target_project_id,
                line=line, reason="duplicate",
            ))

    # D6: merge items first, then new projects
    for decision in request.projects:
        if decision.action == "skip":
            continue
        if decision.action == "merge":
            pid = decision.existing_project_id
            if not pid:
                result.failed_items.append(ImportFailedItem(
                    client_key=decision.client_key, reason="invalid_input",
                    message="并入已有项目缺少项目 ID",
                ))
                continue
            if pid not in project_by_id:
                result.failed_items.append(ImportFailedItem(
                    client_key=decision.client_key, reason="not_found",
                    message="目标项目不存在",
                ))
                continue
            try:
                process_project(decision, pid)
            except Exception:
                result.failed_items.append(ImportFailedItem(
                    client_key=decision.client_key, reason="write_failed",
                    message="写入失败",
                ))
            continue

        # action == "new"
        info = decision.project
        if info is None or not cleaning.clean_text(info.name):
            result.failed_items.append(ImportFailedItem(
                client_key=decision.client_key, reason="invalid_input",
                message="项目名称不能为空",
            ))
            continue
        if new_project_count >= IMPORT_PROJECTS_MAX:
            result.failed_items.append(ImportFailedItem(
                client_key=decision.client_key, reason="invalid_input",
                message="新建项目数超过上限",
            ))
            continue
        clean_info = {
            "name": cleaning.clean_text(info.name),
            "organization": cleaning.clean_text(info.organization),
            "role": cleaning.clean_text(info.role),
            "time": cleaning.clean_text(info.time),
        }
        reused = next((p for p in project_by_id.values() if _project_equal(p.model_dump(), clean_info)), None)
        try:
            if reused is not None:
                project_id = reused.id
                reused_existing = True
            else:
                created_project = svc.create_project(user_id, ProjectCreate(**clean_info, type=info.type))
                project_id = created_project.id
                reused_existing = False
                project_by_id[project_id] = created_project
            new_project_count += 1
            result.created_projects.append(ImportCreatedProject(
                client_key=decision.client_key, project_id=project_id,
                reused_existing=reused_existing,
            ))
            process_project(decision, project_id)
        except Exception:
            result.failed_items.append(ImportFailedItem(
                client_key=decision.client_key, reason="write_failed",
                message="写入失败",
            ))

    # Updates branch: re-check eligibility and expected_version before writing
    # D2：确认更新 = 向目标点追加一条非默认表达（原默认与其他表达不变，不提供覆盖路径）
    _, current_points = svc.snapshot(user_id)
    point_by_id = {p.id: p for p in current_points}
    for upd in request.updates:
        if not upd.confirm:
            continue
        pt = point_by_id.get(upd.point_id)
        if pt is None or pt.source not in ("ai", "ai_edited_by_human") or pt.status not in {"draft", "suggested", "confirmed"}:
            result.failed_items.append(ImportFailedItem(
                point_id=upd.point_id, reason="ineligible",
                message="目标点不存在或不可更新",
            ))
            continue
        if pt.version != upd.expected_version:
            result.failed_items.append(ImportFailedItem(
                point_id=upd.point_id, reason="conflict",
                message="点版本已变化，请刷新后重试",
            ))
            continue
        line = upd.line if upd.line is not None else pt.line
        if cleaning.clean_line(line) is None:
            result.failed_items.append(ImportFailedItem(
                point_id=upd.point_id, reason="invalid_input",
                message="点内容不能为空或超过 2000 字",
            ))
            continue
        try:
            updated = svc.add_expression(
                user_id,
                upd.point_id,
                {
                    "line": line,
                    "tags": upd.tags if upd.tags is not None else pt.tags,
                    "metric": upd.metric,
                    "direction": upd.direction,
                    "source": "ai",
                },
                "human",
            )
            result.updated_points.append(updated)
            point_by_id[updated.id] = updated
        except Exception:
            result.failed_items.append(ImportFailedItem(
                point_id=upd.point_id, reason="write_failed",
                message="写入失败",
            ))

    return result
