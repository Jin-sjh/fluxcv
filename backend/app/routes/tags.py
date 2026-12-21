"""
Tag vocabulary API Routes
标签接口：词表查询、用户的自定义标签与待归位清单、新增自定义标签、处理待归位标签

The vocabulary route is registered before `/{user_id}` so "vocabulary" is never read as a user id.
Writes are async and synchronous inside, like the point library routes.
"""

from fastapi import APIRouter, Depends

from app.models.tag_vocabulary import CustomTagRequest, MigrationConfirmRequest, ResolveTagRequest
from app.modules.point_library import PointLibraryService
from app.modules.tag_vocabulary.vocabulary import get_vocabulary
from app.security import ensure_own_identity, require_current_user

router = APIRouter()
# Open routes (no admin token): see app/routes/__init__.py.
public_router = APIRouter()
service = PointLibraryService()


@public_router.get("/vocabulary")
async def vocabulary():
    """内置词表：能力域、标签（技能、工具）及别名"""
    vocab = get_vocabulary()
    return {
        "version": vocab.version,
        "domains": [{"id": domain_id, "name": name} for domain_id, name in vocab.domains.items()],
        "tags": [
            {"name": t.name, "domain": t.domain, "kind": t.kind, "aliases": list(t.aliases)}
            for t in vocab.tags
        ],
    }


@router.get("/{user_id}")
async def tag_state(user_id: str, identity: dict = Depends(require_current_user)):
    """用户的自定义标签与待归位清单"""
    ensure_own_identity(user_id, identity)
    return service.get_tag_state(user_id)


@router.post("/{user_id}/custom")
async def add_custom_tag(user_id: str, request: CustomTagRequest, identity: dict = Depends(require_current_user)):
    """新增自定义标签（必须指定能力域）"""
    ensure_own_identity(user_id, identity)
    return service.add_custom_tag(user_id, request.name, request.domain)


@router.post("/{user_id}/pending/{raw:path}/resolve")
async def resolve_pending(user_id: str, raw: str, request: ResolveTagRequest, identity: dict = Depends(require_current_user)):
    """把待归位的原始标签归入目标标签"""
    ensure_own_identity(user_id, identity)
    service.resolve_pending_tag(user_id, raw, request.target)
    return {"success": True}


@router.post("/{user_id}/migration/preview")
async def preview_migration(user_id: str, identity: dict = Depends(require_current_user)):
    """标签迁移预览：计划与指纹，不写入"""
    ensure_own_identity(user_id, identity)
    return service.preview_tag_migration(user_id)


@router.post("/{user_id}/migration/confirm")
async def confirm_migration(user_id: str, request: MigrationConfirmRequest, identity: dict = Depends(require_current_user)):
    """按预览确认迁移：指纹须一致，先备份再写入"""
    ensure_own_identity(user_id, identity)
    return service.confirm_tag_migration(user_id, request.fingerprint)
