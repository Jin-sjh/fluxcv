"""
Logo 上传与读取路由（变更 resume-school-tags-company-logos）。

- POST /api/uploads/logos：需登录会话（Bearer），上传 PNG / JPEG / WebP / GIF 图片，返回可公开访问的 URL。
- GET /uploads/logos/{filename}：按随机文件名公开读取，供预览的 <img> 使用；只有合法文件名
  才会在 app/security.py 的网关中放行。
"""

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.models.logo_upload import LogoUploadResponse
from app.modules.logo_upload import service

router = APIRouter()
public_router = APIRouter()


@router.post("/uploads/logos", response_model=LogoUploadResponse)
async def upload_logo(file: UploadFile = File(...)):
    data = await file.read(service.MAX_LOGO_BYTES + 1)
    filename = await run_in_threadpool(service.save_logo, data)
    base = settings.BACKEND_URL.rstrip("/")
    return LogoUploadResponse(url=f"{base}/uploads/logos/{filename}")


@public_router.get("/uploads/logos/{filename}")
async def get_logo(filename: str):
    path = service.logo_path(filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Logo 不存在")
    return FileResponse(
        path,
        media_type=service.media_type_for(filename),
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
