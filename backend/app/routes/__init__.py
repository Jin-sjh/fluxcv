"""
API Routes Package
"""

from fastapi import APIRouter

from app.routes.chat import router as chat_router
from app.routes.config import router as config_router
from app.routes.optimization import router as optimization_router
from app.routes.point_library import router as point_library_router
from app.routes.resume_structure import router as resume_structure_router
from app.routes.resume_selection import router as resume_selection_router
from app.routes.resume_export import router as resume_export_router
from app.routes.gap_fill import router as gap_fill_router
from app.routes.tags import router as tags_router
from app.routes.resume_snapshot import router as resume_snapshot_router
from app.routes.data_entry import data_entry_router
from app.routes.resume_gen import resume_gen_router

api_router = APIRouter()

api_router.include_router(data_entry_router, prefix="/api", tags=["data-entry"])
api_router.include_router(resume_gen_router, prefix="/api", tags=["resume-gen"])
api_router.include_router(chat_router, prefix="/api", tags=["chat"])
api_router.include_router(config_router, prefix="/api", tags=["config"])
api_router.include_router(optimization_router, prefix="/api", tags=["optimization"])
api_router.include_router(point_library_router, prefix="/api/points", tags=["point-library"])
api_router.include_router(resume_structure_router, prefix="/api", tags=["resume-structure"])
api_router.include_router(resume_selection_router, prefix="/api", tags=["resume-selection"])
api_router.include_router(resume_snapshot_router, prefix="/api", tags=["resume-snapshot"])
api_router.include_router(resume_export_router, prefix="/api", tags=["resume-export"])
api_router.include_router(gap_fill_router, prefix="/api", tags=["gap-fill"])
api_router.include_router(tags_router, prefix="/api/tags", tags=["tags"])

__all__ = ["api_router"]
