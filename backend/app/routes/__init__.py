"""
API Routes Package
"""

from fastapi import APIRouter, Depends

from app.security import require_admin_token, require_current_user

from app.routes.config import router as config_router
from app.routes.config import public_router as config_public_router
from app.routes.auth import router as auth_router
from app.routes.admin_accounts import router as admin_accounts_router
from app.routes.admin_credits import router as admin_credits_router
from app.routes.credits import router as credits_router
from app.routes.ai import router as ai_router
from app.routes.point_library import router as point_library_router
from app.routes.resume_structure import router as resume_structure_router
from app.routes.resume_structure import public_router as resume_structure_public_router
from app.routes.resume_selection import router as resume_selection_router
from app.routes.resume_export import router as resume_export_router
from app.routes.gap_fill import router as gap_fill_router
from app.routes.tags import router as tags_router
from app.routes.tags import public_router as tags_public_router
from app.routes.resume_snapshot import router as resume_snapshot_router
from app.routes.uploads import router as uploads_router
from app.routes.uploads import public_router as uploads_public_router
from app.routes.resume_import import router as resume_import_router
from app.routes.data_entry import data_entry_router, data_entry_ops_router

api_router = APIRouter()

# Open routes (GET /api/health, /api/tags/vocabulary, /api/scenarios, auth
# register/login) take no credential. They are mounted before the protected
# routers that share their prefix, so that /api/tags/vocabulary is not captured
# by tags_router's /{user_id} route.
api_router.include_router(config_public_router, prefix="/api", tags=["config"])
api_router.include_router(tags_public_router, prefix="/api/tags", tags=["tags"])
api_router.include_router(resume_structure_public_router, prefix="/api", tags=["resume-structure"])
api_router.include_router(auth_router, prefix="/api/auth", tags=["auth"])

# Ops face: admin token (also enforced by the ASGI AuthGate).
_admin = [Depends(require_admin_token)]
# Session face: login session; the gate hangs the identity on request.state.
_session = [Depends(require_current_user)]

api_router.include_router(data_entry_ops_router, prefix="/api", tags=["data-entry"], dependencies=_admin)
api_router.include_router(ai_router, prefix="/api/ai", tags=["ai"], dependencies=_session)
api_router.include_router(data_entry_router, prefix="/api", tags=["data-entry"], dependencies=_session)
api_router.include_router(config_router, prefix="/api", tags=["config"], dependencies=_admin)
api_router.include_router(admin_accounts_router, prefix="/api/admin", tags=["admin-accounts"], dependencies=_admin)
api_router.include_router(admin_credits_router, prefix="/api/admin", tags=["admin-credits"], dependencies=_admin)
api_router.include_router(credits_router, prefix="/api/credits", tags=["credits"], dependencies=_session)
api_router.include_router(point_library_router, prefix="/api/points", tags=["point-library"], dependencies=_session)
api_router.include_router(resume_structure_router, prefix="/api", tags=["resume-structure"], dependencies=_session)
api_router.include_router(resume_selection_router, prefix="/api", tags=["resume-selection"], dependencies=_session)
api_router.include_router(resume_snapshot_router, prefix="/api", tags=["resume-snapshot"], dependencies=_session)
api_router.include_router(resume_export_router, prefix="/api", tags=["resume-export"], dependencies=_session)
api_router.include_router(gap_fill_router, prefix="/api", tags=["gap-fill"], dependencies=_session)
api_router.include_router(tags_router, prefix="/api/tags", tags=["tags"], dependencies=_session)
api_router.include_router(uploads_router, prefix="/api", tags=["uploads"], dependencies=_session)
api_router.include_router(resume_import_router, prefix="/api", tags=["resume-import"], dependencies=_session)

__all__ = ["api_router", "uploads_public_router"]
