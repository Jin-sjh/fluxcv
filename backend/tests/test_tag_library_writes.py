"""点库写入接入标签归一（任务 2.1–2.3）"""

import json
import uuid

import pytest

from app import database
from app.database import Database
from app.models import PointCreate, PointUpdate, ProjectCreate, RollbackRequest, StatusChange
from app.modules.point_library import PointLibraryService


@pytest.fixture
def svc():
    return PointLibraryService()


@pytest.fixture
def uid():
    return f"tagw_{uuid.uuid4().hex[:10]}"


@pytest.fixture
def project(svc, uid):
    return svc.create_project(uid, ProjectCreate(name="项目甲")).id


def _file(uid):
    return Database.load_point_library(uid)


def _pending(uid):
    return _file(uid)["pending_tags"]


# ---------------------------------------------------------------- 2.1 兼容读取

def test_legacy_file_without_tag_keys_reads_as_empty(svc, uid):
    Database.save_point_library(uid, {
        "schema_version": 1, "user_id": uid, "projects": {}, "points": {}, "history": {},
        "migrated_experience_ids": [],
    })
    assert svc.list_points(uid) == []
    assert svc._load(uid)["custom_tags"] == {}
    assert svc._load(uid)["pending_tags"] == {}


def test_saving_writes_the_tag_keys(svc, uid, project):
    svc.create_point(uid, PointCreate(project_id=project, line="做了一件事"))
    data = _file(uid)
    assert data["custom_tags"] == {}
    assert data["pending_tags"] == {}


# ---------------------------------------------------------------- 2.2 写入归一

def test_create_point_normalizes_and_records_pending(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="分析用户行为",
                                              tags=["数据驱动", "区块链", "Python"]))
    assert point.tags == ["数据分析", "Python"]
    assert _pending(uid) == {"区块链": {"raw": "区块链", "point_ids": [point.id]}}


def test_update_tags_replaces_pending_of_the_same_point(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    assert "区块链" in _pending(uid)
    updated = svc.update_point(uid, point.id, PointUpdate(tags=["Python"]))
    assert updated.tags == ["Python"]
    assert _pending(uid) == {}


def test_update_tags_keeps_pending_only_for_unknown(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    svc.update_point(uid, point.id, PointUpdate(tags=["区块链", "Python"]))
    assert _pending(uid) == {"区块链": {"raw": "区块链", "point_ids": [point.id]}}


def test_suggested_points_are_normalized_and_recorded(svc, uid, project):
    created, skipped = svc.add_suggested_points(uid, [
        PointCreate(project_id=project, line="AI 建议的点", tags=["区块链", "Python"], actor="ai"),
    ])
    assert skipped == []
    assert created[0].tags == ["Python"]
    assert _pending(uid)["区块链"]["point_ids"] == [created[0].id]


def test_rollback_normalizes_historic_tags(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["Python"]))
    svc.update_point(uid, point.id, PointUpdate(tags=["数据分析"]))
    data = _file(uid)
    data["history"][point.id][0]["snapshot"]["tags"] = ["区块链", "Python"]
    Database.save_point_library(uid, data)
    rolled = svc.rollback(uid, point.id, RollbackRequest(version=1))
    assert rolled.tags == ["Python"]
    assert _pending(uid) == {"区块链": {"raw": "区块链", "point_ids": [point.id]}}


def test_delete_point_removes_its_pending_ids(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    svc.delete_point(uid, point.id, actor="human")
    assert _pending(uid) == {}


def test_archive_removes_pending_ids(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    svc.change_status(uid, point.id, StatusChange(action="archive"))
    assert _pending(uid) == {}


def test_pending_keeps_other_points(svc, uid, project):
    first = svc.create_point(uid, PointCreate(project_id=project, line="第一件", tags=["区块链"]))
    second = svc.create_point(uid, PointCreate(project_id=project, line="第二件", tags=["区块链"]))
    svc.delete_point(uid, first.id, actor="human")
    assert _pending(uid)["区块链"]["point_ids"] == [second.id]


# ---------------------------------------------------------------- 2.3 过滤与迁移

def test_list_filter_normalizes_query_tag(svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="分析用户行为", tags=["数据分析"]))
    assert [p.id for p in svc.list_points(uid, tag="数据驱动")] == [point.id]
    assert svc.list_points(uid, tag="区块链") == []


def test_migration_normalizes_tags_and_records_pending(auth_client, auth_user):
    uid = auth_user["user_id"]
    payload = {
        "user_id": uid,
        "user_profile": {
            "user_id": uid,
            "basic_info": {"name": "迁移", "phone": "", "email": ""},
            "education": [],
            "experiences": [{
                "id": "exp_t", "company": "某某公司", "role": "分析师", "time": "2024",
                "description": "", "raw_input": "负责用户分析\n", "tags": ["数据分析", "区块链"],
                "star": None, "type": "work",
            }],
            "honors": [], "skills": [],
        },
    }
    database.DATA_DIR.mkdir(parents=True, exist_ok=True)
    (database.DATA_DIR / f"{uid}.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    database._load_all_data()
    response = auth_client.post(f"/api/points/{uid}/migrate")
    assert response.status_code == 200, response.text
    points = auth_client.get(f"/api/points/{uid}").json()
    assert points and all(p["tags"] == ["数据分析"] for p in points)
    pending = _file(uid)["pending_tags"]
    assert set(pending) == {"区块链"}
