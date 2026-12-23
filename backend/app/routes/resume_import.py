"""
Resume import routes.

POST /api/import/{user_id}/extract - file text extraction (task 1.1)
Additional endpoints (source, extract-experience, commit) added in later tasks.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from starlette.concurrency import run_in_threadpool

from app.exceptions import ResumeImportException
from app.models.resume_import import IMPORT_FILE_MAX_BYTES, ImportTextExtraction
from app.modules.resume_import.text_extraction import extract_text
from app.security import ensure_own_identity, require_current_user
from app.utils import get_logger

logger = get_logger(__name__)

router = APIRouter()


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
