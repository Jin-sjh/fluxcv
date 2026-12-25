"""
Resume import routes.

POST /api/import/{user_id}/extract - file text extraction (task 1.1)
POST /api/import/{user_id}/source - save source text as draft snapshot (task 1.2)
Additional endpoints (extract-experience, commit) added in later tasks.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool
from fastapi.routing import APIRoute

from app.exceptions import ResumeImportException
from app.models.resume_import import (
    IMPORT_FILE_MAX_BYTES,
    ImportCommitRequest,
    ImportCommitResult,
    ImportExtractRequest,
    ImportExtraction,
    ImportSourceRequest,
    ImportTextExtraction,
)
from app.modules.resume_import.service import commit, extract_experience, save_source
from app.modules.resume_import.text_extraction import extract_text
from app.security import ensure_own_identity, require_current_user
from app.utils import get_logger

logger = get_logger(__name__)

# --- route-level validation error handling (task 1.2, G1) --------------------

_IMPORT_VALIDATION_ERROR = "请求参数无效，请检查输入内容"


class _ImportRoute(APIRoute):
    """Map import request validation errors to fixed text without echoing input."""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                return await original(request)
            except RequestValidationError:
                return JSONResponse(
                    status_code=422,
                    content={
                        "status": "error",
                        "code": "INVALID_IMPORT_INPUT",
                        "message": _IMPORT_VALIDATION_ERROR,
                    },
                )

        return handler


router = APIRouter(route_class=_ImportRoute)

# --- task 1.1: extract --------------------------------------------------------


@router.post("/import/{user_id}/extract", response_model=ImportTextExtraction)
async def import_extract(
    user_id: str,
    file: UploadFile = File(...),
    identity: dict = Depends(require_current_user),
):
    """上传简历文件，提取纯文本（不创建快照、不写点库、不调 LLM）。"""
    ensure_own_identity(user_id, identity)
    filename = file.filename or ""
    safe_name = Path(filename).name
    data = await file.read(IMPORT_FILE_MAX_BYTES + 1)

    try:
        text, safe_name = await run_in_threadpool(extract_text, filename, data)
    except ResumeImportException as exc:
        logger.warning(
            "import extract failed: user_id=%s file=%s size=%d code=%s",
            user_id, safe_name, len(data), exc.code,
        )
        raise

    logger.info(
        "import extract ok: user_id=%s file=%s size=%d",
        user_id, safe_name, len(data),
    )
    return ImportTextExtraction(text=text, filename=safe_name)


# --- task 1.2: source ---------------------------------------------------------


@router.post("/import/{user_id}/source", response_model=None)
async def import_source(
    user_id: str,
    request: ImportSourceRequest,
    identity: dict = Depends(require_current_user),
):
    """保存简历原文为草稿快照。"""
    ensure_own_identity(user_id, identity)
    return await save_source(user_id, request)


# --- task 2.2: extract-experience ---------------------------------------------


@router.post("/import/{user_id}/extract-experience", response_model=ImportExtraction, response_model_exclude_unset=True)
async def import_extract_experience(
    user_id: str,
    request: ImportExtractRequest,
    identity: dict = Depends(require_current_user),
):
    """只读抽取经历类段落与档案字段候选，返回候选与去重标注。"""
    ensure_own_identity(user_id, identity)
    return await extract_experience(user_id, request)


# --- task 2.4: commit ---------------------------------------------------------


@router.post("/import/{user_id}/commit", response_model=ImportCommitResult)
async def import_commit(
    user_id: str,
    request: ImportCommitRequest,
    identity: dict = Depends(require_current_user),
):
    """用户确认写入点库。"""
    ensure_own_identity(user_id, identity)
    return await commit(user_id, request)
