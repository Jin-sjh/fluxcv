"""
Resume import service layer.

save_source: creates a draft snapshot with the given text as markup (task 1.2).
extract_experience: read-only LLM extraction with deterministic cleaning, matching
and suggested-update validation (task 2.2).
"""

from typing import Dict, List, Optional

from app.exceptions import ResumeImportException
from app.models.base import ScenarioKey
from app.models.resume_import import (
    IMPORT_EXTRACT_MAX_CHARS,
    ImportExtractRequest,
    ImportExtraction,
    ImportPointCandidate,
    ImportPointDuplicate,
    ImportProjectCandidate,
    ImportProjectMatch,
    ImportProjectMatchCandidate,
    ImportSourceRequest,
    LLMResumeImport,
    SuggestedUpdate,
    SuggestedUpdateNew,
    SuggestedUpdateOld,
)
from app.models.resume_snapshot import ResumeCreateRequest, ResumeSnapshot
from app.modules.point_library.service import PointLibraryService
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


async def extract_experience(user_id: str, request: ImportExtractRequest) -> ImportExtraction:
    """只读抽取经历类段落，返回项目/点候选、去重标注和建议更新。"""
    text = request.text
    if not text.strip() or len(text.strip()) > IMPORT_EXTRACT_MAX_CHARS:
        raise ResumeImportException(
            message="原文超过 30000 字，暂不支持自动抽取，仍可保存为快照",
            code="TEXT_TOO_LONG",
            status_code=422,
        )

    projects, points = PointLibraryService().snapshot(user_id)
    existing_points_payload = [
        {"point_id": p.id, "project_id": p.project_id, "line": p.line,
         "tags": p.tags, "metric": p.metric, "source": p.source, "status": p.status}
        for p in points
    ]
    messages = prompts.build_messages(text, existing_points_payload)

    try:
        draft = await llm_gateway.structured("resume_import", LLMResumeImport, messages)
    except GatewayError as exc:
        if exc.kind == "not_configured":
            raise _not_configured()
        logger.warning("import extract-experience failed: user_id=%s reason=%s", user_id, exc.kind)
        raise _failed(exc.kind)
    except Exception as exc:
        logger.error("import extract-experience failed: user_id=%s error=%s", user_id, llm_redact.redact(str(exc)))
        raise _failed("upstream_error")

    cleaned_projects = cleaning.clean_projects(draft.projects)
    point_by_id = {p.id: p for p in points}
    project_names = {p.id: p.name for p in projects}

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

    suggested: List[SuggestedUpdate] = []
    for raw in draft.suggested_updates:
        if not isinstance(raw, dict):
            continue
        res = matching.eligible_suggested_update(raw, points, project_names)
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

    return ImportExtraction(projects=candidates, suggested_updates=suggested)
