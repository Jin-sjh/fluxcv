"""D7：回滚与历史展示对旧形状快照（无 `expressions` 键）的兼容。

旧快照只含 line/tags/metric：rollback 经 D6 助手合成唯一默认表达；
get_history 读取时合成，输出恒含 expressions。
"""

import pytest

from app.database import Database
from app.models.point import PointCreate, PointUpdate, ProjectCreate, RollbackRequest
from app.modules.point_library import PointLibraryService


@pytest.fixture
def svc():
    return PointLibraryService()


def _seed_point_with_legacy_history(svc, uid):
    """建点（v1 历史为正常新形状）后把 v1 快照改写为旧形状（删 expressions 键）。"""
    project = svc.create_project(uid, ProjectCreate(name="项目A"))
    pt = svc.create_point(
        uid,
        PointCreate(project_id=project.id, line="旧描述", tags=["Python"], metric="10%"),
    )
    # 产生 v2
    svc.update_point(uid, pt.id, PointUpdate(line="新描述"))
    # 把 v1 快照改回旧形状（模拟迁移前的历史）
    data = Database.load_point_library(uid)
    for entry in data["history"][pt.id]:
        if entry["version"] == 1:
            entry["snapshot"].pop("expressions", None)
    Database.save_point_library(uid, data)
    return pt


def test_rollback_to_legacy_snapshot_synthesizes_default(svc, uid):
    pt = _seed_point_with_legacy_history(svc, uid)
    updated = svc.rollback(uid, pt.id, RollbackRequest(version=1, actor="human"))
    # 内容回到 v1
    assert updated.line == "旧描述"
    assert updated.tags == ["Python"]
    assert updated.metric == "10%"
    # 旧形状快照 → 合成恰好一条默认表达
    assert len(updated.expressions) == 1
    assert updated.expressions[0].is_default is True
    assert updated.expressions[0].line == "旧描述"
    assert updated.version == 3


def test_get_history_synthesizes_legacy_snapshots(svc, uid):
    pt = _seed_point_with_legacy_history(svc, uid)
    history = svc.get_history(uid, pt.id)
    assert len(history) == 2
    v1 = next(h for h in history if h.version == 1)
    # 旧形状快照读取时合成：恒含 expressions 且恰一条默认
    assert len(v1.snapshot.expressions) == 1
    assert v1.snapshot.expressions[0].is_default is True
    assert v1.snapshot.expressions[0].line == "旧描述"
    # 合成表达 source 取该点来源（delta：source 取该点来源）
    assert v1.snapshot.expressions[0].source == v1.snapshot.source
    v2 = next(h for h in history if h.version == 2)
    assert len(v2.snapshot.expressions) == 1


def test_rollback_to_new_snapshot_keeps_all_expressions(svc, uid):
    """含 expressions 的快照直接采用全部表达（新旧形状分流）。"""
    project = svc.create_project("u_rb_new", ProjectCreate(name="项目B"))
    pt = svc.create_point(
        "u_rb_new",
        PointCreate(project_id=project.id, line="v1描述", tags=[], metric=None, actor="ai"),
    )
    svc.add_expression("u_rb_new", pt.id, {"line": "v1补充", "tags": [], "metric": None}, "ai")
    svc.update_point("u_rb_new", pt.id, PointUpdate(line="v2描述"))
    updated = svc.rollback("u_rb_new", pt.id, RollbackRequest(version=2, actor="human"))
    # v2 快照含 2 条表达，回滚后全部恢复
    assert len(updated.expressions) == 2
    assert {e.line for e in updated.expressions} == {"v1描述", "v1补充"}


def test_rollback_normalizes_default_expression_tags(svc, uid):
    """历史契约：回滚采用快照表达后仍归一历史标签（默认表达 tags 覆写为归一值）。"""
    project = svc.create_project("u_rb_norm", ProjectCreate(name="项目C"))
    pt = svc.create_point(
        "u_rb_norm",
        PointCreate(project_id="".join([]) or project.id, line="初版", tags=["Python"], actor="ai"),
    )
    svc.update_point("u_rb_norm", pt.id, PointUpdate(tags=["数据分析"]))
    from app.database import Database
    data = Database.load_point_library("u_rb_norm")
    for entry in data["history"][pt.id]:
        if entry["version"] == 1:
            for expr in entry["snapshot"]["expressions"]:
                if expr["is_default"]:
                    expr["tags"] = ["区块链", "Python"]
            entry["snapshot"]["tags"] = ["区块链", "Python"]
    Database.save_point_library("u_rb_norm", data)
    rolled = svc.rollback("u_rb_norm", pt.id, RollbackRequest(version=1, actor="human"))
    assert rolled.tags == ["Python"]
    assert any(
        entry["raw"] == "区块链" and pt.id in entry["point_ids"]
        for entry in svc._load("u_rb_norm")["pending_tags"].values()
    )
