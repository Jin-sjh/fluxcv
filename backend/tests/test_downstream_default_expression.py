"""AC7 / D10：gap_fill 草稿上下文与 resume-structure 经历模块读取默认表达。

D1 下点级 line/tags/metric 是默认表达镜像（模型校验器强制），设默认切换后
两处下游读取必须反映新默认表达内容，点级旧字段不回归。
"""

import pytest

from app.models.point import PointCreate, ProjectCreate
from app.modules.gap_fill.prompts import _existing_points
from app.modules.point_library import PointLibraryService
from app.modules.resume_structure.service import assemble


@pytest.fixture
def svc():
    return PointLibraryService()


def _seed_two_expressions(svc, uid):
    project = svc.create_project(uid, ProjectCreate(name="项目A", type="project", time="2026-01"))
    pt = svc.create_point(
        uid,
        PointCreate(project_id=project.id, line="默认写法", tags=["Python"], metric="10%", actor="ai"),
    )
    svc.add_expression(uid, pt.id, {"line": "备选写法", "tags": ["Go"], "metric": "60%"}, "ai")
    # 切换默认到备选（tags "Go" 不在词表 → 该表达 tags 为空、Go 进 pending，不影响断言维度）
    exprs = svc.get_point(uid, pt.id).expressions
    other = next(e for e in exprs if not e.is_default)
    svc.set_default_expression(uid, pt.id, other.id, "human")
    # 置为 confirmed（下游结构只读 confirmed/locked）
    from app.models.point import StatusChange
    pt = svc.change_status(uid, pt.id, StatusChange(action="confirm", actor="human"))
    return project, svc.get_point(uid, pt.id)


def test_gap_fill_context_reads_default_expression(svc, uid):
    project, pt = _seed_two_expressions(svc, uid)
    rows = _existing_points([pt], project.id)
    assert len(rows) == 1
    # 点级 line 已是镜像 = 新默认表达内容
    assert rows[0]["line"] == "备选写法"


def test_resume_structure_reads_default_expression(svc, uid):
    project, pt = _seed_two_expressions(svc, uid)
    from app.modules.resume_structure.service import _experience_entries
    from app.modules.resume_structure.templates import get_templates

    template = get_templates()["internship"]
    entries = _experience_entries([project], [pt], template)
    assert len(entries) == 1
    module_points = list(entries.values())[0]
    points = module_points[0]["points"]
    assert len(points) == 1
    assert points[0]["line"] == "备选写法"
    # "Go" 不在词表 → 该表达 tags 为空、Go 进待归位
    assert points[0]["tags"] == []
    assert points[0]["metric"] == "60%"
    # expressions 事实源仍在（含两条，is_default 已切换）
    assert len(points[0]["expressions"]) == 2
