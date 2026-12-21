"""
API Routes Package
"""

from fastapi import APIRouter, Depends

from app.security import require_admin_token

from app.routes.config import router as config_router
from app.routes.config import public_router as config_public_router
from app.routes.auth import router as auth_router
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
from app.routes.data_entry import data_entry_router

api_router = APIRouter()

# Open routes (GET /api/health, /api/tags/vocabulary, /api/scenarios) take no token.
# They are mounted before the protected routers that share their prefix, so that
# /api/tags/vocabulary is not captured by tags_router's /{user_id} route.
api_router.include_router(config_public_router, prefix="/api", tags=["config"])
api_router.include_router(tags_public_router, prefix="/api/tags", tags=["tags"])
api_router.include_router(resume_structure_public_router, prefix="/api", tags=["resume-structure"])

# Auth routes are public at mount time: register/login take no credential and
# logout/change-password carry their own Bearer session dependency. The admin
# token still guards them at the ASGI gate until the session gateway lands.
api_router.include_router(auth_router, prefix="/api/auth", tags=["auth"])

# Every other /api route requires the admin token (app/security.py).
_admin = [Depends(require_admin_token)]
api_router.include_router(data_entry_router, prefix="/api", tags=["data-entry"], dependencies=_admin)
api_router.include_router(config_router, prefix="/api", tags=["config"], dependencies=_admin)
api_router.include_router(point_library_router, prefix="/api/points", tags=["point-library"], dependencies=_admin)
api_router.include_router(resume_structure_router, prefix="/api", tags=["resume-structure"], dependencies=_admin)
api_router.include_router(resume_selection_router, prefix="/api", tags=["resume-selection"], dependencies=_admin)
api_router.include_router(resume_snapshot_router, prefix="/api", tags=["resume-snapshot"], dependencies=_admin)
api_router.include_router(resume_export_router, prefix="/api", tags=["resume-export"], dependencies=_admin)
api_router.include_router(gap_fill_router, prefix="/api", tags=["gap-fill"], dependencies=_admin)
api_router.include_router(tags_router, prefix="/api/tags", tags=["tags"], dependencies=_admin)
api_router.include_router(uploads_router, prefix="/api", tags=["uploads"], dependencies=_admin)

__all__ = ["api_router", "uploads_public_router"]
