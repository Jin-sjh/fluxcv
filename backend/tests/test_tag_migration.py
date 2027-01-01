"""标签迁移：计划、指纹、预览与确认（任务 4.1–4.3）"""

import copy

import pytest

from app import database
from app.database import Database
from app.models import PointCreate, ProjectCreate, StatusChange
from app.modules.point_library import PointLibraryService
from app.modules.tag_vocabulary.migration import build_plan, fingerprint
from app.modules.tag_vocabulary.vocabulary import load_vocabulary

VOCAB = load_vocabulary()


def _point(pid, tags, status="confirmed", line=None, version=1, ts="2026-01-01T00:00:00+00:00"):
    return {
        "id": pid, "project_id": "p1", "line": line or f"描述 {pid}", "tags": list(tags), "metric": None,
        "status": status, "source": "human", "version": version, "updated_by": "human",
        "created_at": ts, "updated_at": ts, "archived_from": None,
    }


def _data(*points, custom=None, pending=None):
    return {
        "points": {p["id"]: p for p in points},
        "custom_tags": custom or {},
        "pending_tags": pending or {},
        "history": {}, "projects": {},
    }


# ---------------------------------------------------------------- 4.1 计划与指纹（纯函数）

def test_plan_classifies_mapped_pending_and_unchanged():
    data = _data(
        _point("a", ["数据驱动", "Python"]),       # 别名映射 -> 映射
        _point("b", ["区块链"]),                  # 未知 -> 待归位
        _point("c", ["Python"]),                  # 已是标准 -> 不变
    )
    plan = build_plan(data, VOCAB, {})
    assert plan["mapped"] == [
        {"point_id": "a", "from": ["数据驱动", "Python"], "to": ["数据分析", "Python"]},
        {"point_id": "b", "from": ["区块链"], "to": []},  # 未知标签从点上移走
    ]
    assert plan["pending"] == [{"raw": "区块链", "point_ids": ["b"]}]
    assert plan["unchanged"] == 1


def test_plan_point_with_pending_is_in_both_lists_when_tags_change():
    data = _data(_point("a", ["数据驱动", "区块链"]))
    plan = build_plan(data, VOCAB, {})
    assert plan["mapped"] == [{"point_id": "a", "from": ["数据驱动", "区块链"], "to": ["数据分析"]}]
    assert plan["pending"] == [{"raw": "区块链", "point_ids": ["a"]}]


def test_plan_skips_archived_points():
    data = _data(_point("a", ["区块链"], status="archived"))
    plan = build_plan(data, VOCAB, {})
    assert plan == {"tags": [], "mapped": [], "pending": [], "unchanged": 0}


def test_plan_uses_custom_tags():
    data = _data(_point("a", ["内部工具"]))
    plan = build_plan(data, VOCAB, {"内部工具": "tech"})
    assert plan["mapped"] == [] and plan["pending"] == [] and plan["unchanged"] == 1


def test_plan_does_not_mutate_input():
    data = _data(_point("a", ["区块链"]))
    before = copy.deepcopy(data)
    build_plan(data, VOCAB, {})
    assert data == before


def test_fingerprint_ignores_timestamps_and_history():
    first = _data(_point("a", ["Python"], ts="2026-01-01T00:00:00+00:00"))
    second = _data(_point("a", ["Python"], ts="2030-05-05T10:00:00+00:00"))
    second["history"] = {"a": [{"version": 1}]}
    assert fingerprint(first) == fingerprint(second)


def test_fingerprint_changes_when_tags_or_points_change():
    base = _data(_point("a", ["Python"]))
    changed_tags = _data(_point("a", ["数据驱动"]))
    added_point = _data(_point("a", ["Python"]), _point("b", ["SQL"]))
    assert fingerprint(base) != fingerprint(changed_tags)
    assert fingerprint(base) != fingerprint(added_point)


def test_fingerprint_is_stable_for_same_content():
    assert fingerprint(_data(_point("a", ["Python"]))) == fingerprint(_data(_point("a", ["Python"])))


# ---------------------------------------------------------------- 4.2 / 4.3 接口与写入

@pytest.fixture
def svc():
    return PointLibraryService()


@pytest.fixture
def uid(auth_user):
    return auth_user["user_id"]


@pytest.fixture
def project(svc, uid):
    return svc.create_project(uid, ProjectCreate(name="项目甲")).id


def _raw_data(uid):
    from db_helpers import point_library_row

    return point_library_row(uid)["data"]


def _backups(uid):
    from db_helpers import backup_rows

    return backup_rows(uid)


def _legacy_point(svc, uid, project, tags):
    """用不做归一的方式写入带有旧标签的点（模拟归一规则上线前的数据）。版本 1 的历史快照同步改成旧标签。"""
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事"))
    data = Database.load_point_library(uid)
    entry = data["points"][point.id]
    entry["tags"] = list(tags)
    for expr in entry["expressions"]:
        if expr["is_default"]:
            expr["tags"] = list(tags)
    hist = data["history"][point.id][0]["snapshot"]
    hist["tags"] = list(tags)
    for expr in hist["expressions"]:
        if expr["is_default"]:
            expr["tags"] = list(tags)
    Database.save_point_library(uid, data)
    return point.id


def test_preview_returns_plan_and_fingerprint_without_writing(auth_client, svc, uid, project):
    _legacy_point(svc, uid, project, ["区块链", "数据驱动"])
    before = _raw_data(uid)
    response = auth_client.post(f"/api/tags/{uid}/migration/preview")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["fingerprint"] and len(body["fingerprint"]) == 64
    assert body["pending"][0]["raw"] == "区块链"
    assert body["mapped"][0]["to"] == ["数据分析"]
    assert _raw_data(uid) == before


def test_confirm_stale_plan_is_rejected_and_nothing_written(auth_client, svc, uid, project):
    point_id = _legacy_point(svc, uid, project, ["区块链"])
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]
    svc.create_point(uid, PointCreate(project_id=project, line="新增的点", tags=["Python"]))
    before = _raw_data(uid)
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 409
    assert response.json()["code"] == "STALE_PLAN"
    assert _raw_data(uid) == before
    assert _backups(uid) == []
    assert svc.get_point(uid, point_id).version == 1


def test_confirm_writes_backup_then_migrates(auth_client, svc, uid, project):
    point_id = _legacy_point(svc, uid, project, ["区块链", "数据驱动"])
    original = _raw_data(uid)
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 200, response.text
    backups = _backups(uid)
    assert len(backups) == 1
    assert backups[0]["data"] == original
    assert backups[0]["name"].startswith(f"{uid}-") and backups[0]["name"].endswith(".json")
    migrated = svc.get_point(uid, point_id)
    assert migrated.tags == ["数据分析"]
    assert migrated.version == 2
    history = svc.get_history(uid, point_id)
    assert history[-1].action == "tag_migration"
    assert history[-1].snapshot.tags == ["数据分析"]
    assert history[0].snapshot.tags == ["区块链", "数据驱动"]
    assert auth_client.get(f"/api/tags/{uid}").json()["pending"] == [{"raw": "区块链", "point_count": 1}]


def test_confirm_migration_keeps_default_expression_in_sync(auth_client, svc, uid, project):
    """D1/D4：默认表达是 source of truth，迁移确认后默认表达的 tags 必须与点级 tags 和最新历史快照一致。"""
    point_id = _legacy_point(svc, uid, project, ["区块链", "数据驱动"])
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 200, response.text
    migrated = svc.get_point(uid, point_id)
    assert migrated.tags == ["数据分析"]
    defaults = [e for e in migrated.expressions if e.is_default]
    assert len(defaults) == 1
    assert defaults[0].tags == ["数据分析"]


def test_confirm_with_no_changes_writes_nothing(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["Python"]))
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 200, response.text
    assert svc.get_point(uid, point.id).version == 1
    assert _backups(uid) == []


def test_backup_failure_aborts_migration(auth_client, svc, uid, project, monkeypatch):
    point_id = _legacy_point(svc, uid, project, ["区块链"])
    before = _raw_data(uid)
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]

    def broken(user_id):
        raise OSError("backup folder is read-only")

    monkeypatch.setattr(database.Database, "backup_point_library", staticmethod(broken))
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 500
    assert response.json()["code"] == "BACKUP_FAILED"
    assert _raw_data(uid) == before
    assert svc.get_point(uid, point_id).version == 1


def test_archived_points_are_not_migrated(auth_client, svc, uid, project):
    point_id = _legacy_point(svc, uid, project, ["区块链"])
    svc.change_status(uid, point_id, StatusChange(action="archive"))
    fp = auth_client.post(f"/api/tags/{uid}/migration/preview").json()["fingerprint"]
    response = auth_client.post(f"/api/tags/{uid}/migration/confirm", json={"fingerprint": fp})
    assert response.status_code == 200, response.text
    assert svc.get_point(uid, point_id).tags == ["区块链"]


def test_plan_reports_result_per_raw_tag():
    data = _data(
        _point("a", ["数据驱动", "Python"]),
        _point("b", ["区块链", "Python"]),
    )
    tags = {t["raw"]: t for t in build_plan(data, VOCAB, {})["tags"]}
    assert tags["数据驱动"] == {"raw": "数据驱动", "result": "mapped", "to": "数据分析", "point_count": 1}
    assert tags["Python"] == {"raw": "Python", "result": "standard", "to": "Python", "point_count": 2}
    assert tags["区块链"] == {"raw": "区块链", "result": "pending", "to": None, "point_count": 1}
