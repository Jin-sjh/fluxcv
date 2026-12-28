"""
Point library import write method tests (task 2.3)

add_import_points: draft+ai, version history, dedup, tag normalization, no change to existing points.
"""

import pytest

from app.exceptions import PointLibraryException
from app.models.point import PointCreate, ProjectCreate, StatusChange
from app.modules.point_library.service import PointLibraryService


@pytest.fixture
def svc():
    return PointLibraryService()


def _project(svc, uid, name="项目A"):
    return svc.create_project(uid, ProjectCreate(name=name))


class TestAddImportPoints:
    def test_creates_draft_ai_points_with_history(self, svc, uid):
        proj = _project(svc, uid)
        items = [
            {"line": "搭建数据看板", "tags": ["Python", "SQL"], "metric": "30%"},
            {"line": "优化查询性能", "tags": [], "metric": None},
        ]
        created, skipped = svc.add_import_points(uid, proj.id, items)
        assert len(created) == 2 and skipped == []
        pt = created[0]
        assert pt.status == "draft"
        assert pt.source == "ai"
        assert pt.version == 1
        assert pt.updated_by == "human"
        assert pt.project_id == proj.id

        from app.database import Database
        data = Database.load_point_library(uid)
        hist = data["history"][pt.id]
        assert len(hist) == 1
        assert hist[0]["actor"] == "human"
        assert hist[0]["action"] == "import"
        assert hist[0]["version"] == 1

    def test_tag_normalization_and_pending(self, svc, uid):
        proj = _project(svc, uid)
        created, _ = svc.add_import_points(uid, proj.id, [{"line": "做了X", "tags": ["Python", "未知标签XYZ"]}])
        assert len(created) == 1
        state = svc.get_tag_state(uid)
        assert {"raw": "未知标签XYZ", "point_count": 1} in state["pending"]

    def test_dedup_against_all_statuses_including_archived(self, svc, uid):
        proj = _project(svc, uid)
        existing = svc.create_point(uid, PointCreate(project_id=proj.id, line="已有描述", status="confirmed"))
        # archive it
        svc.change_status(uid, existing.id, StatusChange(action="archive"))
        items = [
            {"line": "已有描述", "tags": [], "metric": None},
            {"line": "  已有描述  ", "tags": [], "metric": None},  # line_key same
        ]
        created, skipped = svc.add_import_points(uid, proj.id, items)
        assert created == []
        assert len(skipped) == 2

    def test_dedup_within_same_batch(self, svc, uid):
        proj = _project(svc, uid)
        items = [
            {"line": "做了X", "tags": [], "metric": None},
            {"line": "  做了X  ", "tags": [], "metric": None},
            {"line": "做了Y", "tags": [], "metric": None},
        ]
        created, skipped = svc.add_import_points(uid, proj.id, items)
        assert len(created) == 2 and len(skipped) == 1
        assert created[0].line == "做了X" and created[1].line == "做了Y"

    def test_existing_points_untouched(self, svc, uid):
        proj = _project(svc, uid)
        pt = svc.create_point(uid, PointCreate(project_id=proj.id, line="原始描述", tags=["Python"], status="confirmed"))
        before = pt.model_dump()
        svc.add_import_points(uid, proj.id, [{"line": "新增描述", "tags": [], "metric": None}])
        after = svc.get_point(uid, pt.id).model_dump()
        assert after == before

    def test_project_not_found(self, svc, uid):
        with pytest.raises(PointLibraryException) as exc:
            svc.add_import_points(uid, "nonexistent", [{"line": "x", "tags": [], "metric": None}])
        assert exc.value.code == "PROJECT_NOT_FOUND"

    def test_empty_items_no_write(self, svc, uid):
        proj = _project(svc, uid)
        created, skipped = svc.add_import_points(uid, proj.id, [])
        assert created == [] and skipped == []

    def test_only_skipped_no_write(self, svc, uid):
        proj = _project(svc, uid)
        svc.create_point(uid, PointCreate(project_id=proj.id, line="已有"))
        from app.database import Database
        before = Database.load_point_library(uid)
        created, skipped = svc.add_import_points(uid, proj.id, [{"line": "已有", "tags": [], "metric": None}])
        assert created == [] and len(skipped) == 1
        assert Database.load_point_library(uid) == before


def test_point_library_writes_leave_user_profiles_untouched(svc):
    from app import database

    uid = "pointimport_profile"
    database.Database.store_profile_document(uid, {"user_id": uid, "name": "保留"})
    proj = _project(svc, uid)
    svc.add_import_points(uid, proj.id, [{"line": "描述", "tags": ["Python"], "metric": None}])
    assert database.Database.load_point_library(uid)["points"]
    from db_helpers import profile_documents

    assert profile_documents() == {uid: {"user_id": uid, "name": "保留"}}
