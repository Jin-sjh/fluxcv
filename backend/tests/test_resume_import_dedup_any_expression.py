"""D5：去重匹配扩展到任意表达——新描述与点任一表达 line_key 相等即同一现有点。

覆盖 add_import_points 与 add_suggested_points 两条去重路径。
"""

import pytest

from app.models.point import PointCreate, ProjectCreate
from app.modules.point_library import PointLibraryService


@pytest.fixture
def svc():
    return PointLibraryService()


def _seed_point_with_expression(svc, uid, default_line="AI 应用写法", extra_line="后端写法"):
    project = svc.create_project(uid, ProjectCreate(name="项目A"))
    pt = svc.create_point(
        uid,
        PointCreate(project_id=project.id, line=default_line, tags=["Python"], metric="10%", actor="ai"),
    )
    if extra_line:
        svc.add_expression(uid, pt.id, {"line": extra_line, "tags": ["数据分析"], "metric": "60%"}, "ai")
    return project, svc.get_point(uid, pt.id)


def test_import_dedup_hits_default_expression(svc, uid):
    project, pt = _seed_point_with_expression(svc, uid, extra_line=None)
    created, skipped = svc.add_import_points(uid, project.id, [{"line": "AI 应用写法", "tags": [], "metric": None}])
    assert created == []
    assert skipped == ["AI 应用写法"]


def test_import_dedup_hits_non_default_expression(svc, uid):
    project, pt = _seed_point_with_expression(svc, uid)
    created, skipped = svc.add_import_points(uid, project.id, [{"line": "后端写法", "tags": [], "metric": None}])
    assert created == []
    assert skipped == ["后端写法"]


def test_import_no_hit_creates_new_point(svc, uid):
    project, pt = _seed_point_with_expression(svc, uid)
    created, skipped = svc.add_import_points(uid, project.id, [{"line": "全新描述", "tags": [], "metric": None}])
    assert len(created) == 1 and created[0].id != pt.id
    assert skipped == []


def test_suggested_dedup_hits_non_default_expression(svc, uid):
    project, pt = _seed_point_with_expression(svc, uid)
    requests = [PointCreate(project_id=project.id, line="后端写法", tags=[], metric=None, actor="ai")]
    created, skipped = svc.add_suggested_points(uid, requests)
    assert created == []
    assert skipped == ["后端写法"]


def test_suggested_no_hit_creates_new_point(svc, uid):
    project, pt = _seed_point_with_expression(svc, uid)
    requests = [PointCreate(project_id=project.id, line="全新描述", tags=[], metric=None, actor="ai")]
    created, skipped = svc.add_suggested_points(uid, requests)
    assert len(created) == 1 and created[0].id != pt.id
    assert skipped == []
