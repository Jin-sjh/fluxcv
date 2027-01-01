"""标签接口：词表查询、用户标签清单、自定义标签、待归位处理（任务 3.1–3.3）"""

from urllib.parse import quote

import pytest

from app.database import Database
from app.models import PointCreate, ProjectCreate, StatusChange
from app.modules.point_library import PointLibraryService


@pytest.fixture
def svc():
    return PointLibraryService()


@pytest.fixture
def project(svc, uid):
    return svc.create_project(uid, ProjectCreate(name="项目甲")).id


def _state(auth_client, uid):
    response = auth_client.get(f"/api/tags/{uid}")
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------- 3.1 查询

def test_vocabulary_lists_domains_tags_and_aliases(auth_client):
    body = auth_client.get("/api/tags/vocabulary").json()
    assert len(body["domains"]) == 11
    frontend = next(t for t in body["tags"] if t["name"] == "前端开发")
    assert frontend == {"name": "前端开发", "domain": "tech", "kind": "skill", "aliases": []}
    data = next(t for t in body["tags"] if t["name"] == "数据分析")
    assert "数据驱动" in data["aliases"]


def test_state_of_unknown_user_is_empty(auth_client, uid):
    assert _state(auth_client, uid) == {"custom": [], "pending": []}


def test_invalid_user_id_is_rejected(auth_client):
    response = auth_client.get("/api/tags/bad.id")
    assert response.status_code == 403
    assert response.json()["code"] == "ACCESS_DENIED"


def test_state_lists_pending_with_point_count(auth_client, svc, uid, project):
    svc.create_point(uid, PointCreate(project_id=project, line="一件事", tags=["区块链"]))
    svc.create_point(uid, PointCreate(project_id=project, line="另一件事", tags=["区块链"]))
    assert _state(auth_client, uid) == {"custom": [], "pending": [{"raw": "区块链", "point_count": 2}]}


# ---------------------------------------------------------------- 3.2 自定义标签

def test_add_custom_tag_is_stored_and_listed(auth_client, uid):
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    assert response.status_code == 200, response.text
    assert response.json() == {"name": "内部工具", "domain": "tech"}
    assert _state(auth_client, uid)["custom"] == [{"name": "内部工具", "domain": "tech"}]


def test_custom_tag_with_unknown_domain_is_rejected_and_not_written(auth_client, uid):
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "不存在的域"})
    assert response.status_code == 422
    assert response.json()["code"] == "UNKNOWN_DOMAIN"
    assert _state(auth_client, uid)["custom"] == []


def test_custom_tag_conflicting_with_standard_is_rejected(auth_client, uid):
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "python", "domain": "tech"})
    assert response.status_code == 409
    assert response.json()["code"] == "TAG_CONFLICT"
    assert _state(auth_client, uid)["custom"] == []


def test_custom_tag_conflicting_with_alias_is_rejected(auth_client, uid):
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "数据驱动", "domain": "data"})
    assert response.status_code == 409
    assert response.json()["code"] == "TAG_CONFLICT"


def test_repeating_same_custom_tag_is_idempotent(auth_client, uid):
    auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    assert response.status_code == 200
    assert len(_state(auth_client, uid)["custom"]) == 1


def test_same_custom_name_with_other_domain_is_rejected(auth_client, uid):
    auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    response = auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "product"})
    assert response.status_code == 409
    assert response.json()["code"] == "TAG_CONFLICT"
    assert _state(auth_client, uid)["custom"] == [{"name": "内部工具", "domain": "tech"}]


def test_custom_tag_is_kept_on_points_and_not_pending(auth_client, svc, uid, project):
    auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["内部工具"]))
    assert point.tags == ["内部工具"]
    assert _state(auth_client, uid)["pending"] == []


# ---------------------------------------------------------------- 3.3 处理待归位

def test_resolve_pending_to_standard_tag(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    updated = svc.get_point(uid, point.id)
    assert updated.tags == ["Python"]
    assert updated.version == 2
    history = svc.get_history(uid, point.id)
    assert history[-1].action == "tag_resolve"
    assert _state(auth_client, uid)["pending"] == []


def test_resolve_to_alias_stores_standard_name(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "数据驱动"})
    assert svc.get_point(uid, point.id).tags == ["数据分析"]


def test_resolve_to_custom_tag(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    auth_client.post(f"/api/tags/{uid}/custom", json={"name": "内部工具", "domain": "tech"})
    auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "内部工具"})
    assert svc.get_point(uid, point.id).tags == ["内部工具"]


def test_resolve_with_unknown_target_is_rejected(auth_client, svc, uid, project):
    svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "乱写"})
    assert response.status_code == 422
    assert response.json()["code"] == "UNKNOWN_TAG"
    assert _state(auth_client, uid)["pending"] == [{"raw": "区块链", "point_count": 1}]


def test_resolve_unknown_raw_returns_404(auth_client, uid):
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('没有')}/resolve", json={"target": "Python"})
    assert response.status_code == 404
    assert response.json()["code"] == "PENDING_NOT_FOUND"


def test_resolve_skips_archived_point_without_error(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    svc.change_status(uid, point.id, StatusChange(action="archive"))
    # 归档时清单已移除该点；这里人为留下一条指向归档点的记录，覆盖“跳过归档点”的防御分支
    data = Database.load_point_library(uid)
    data["pending_tags"]["区块链"] = {"raw": "区块链", "point_ids": [point.id]}
    Database.save_point_library(uid, data)
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    archived = svc.get_point(uid, point.id)
    assert archived.status == "archived"
    assert archived.version == 2
    assert _state(auth_client, uid)["pending"] == []


def test_resolve_raw_with_space_in_url(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块 链"]))
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块 链')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    assert svc.get_point(uid, point.id).tags == ["Python"]


def test_resolve_accepts_raw_containing_slash(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["CI/CD"]))
    assert _state(auth_client, uid)["pending"] == [{"raw": "CI/CD", "point_count": 1}]
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('CI/CD', safe='')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    assert svc.get_point(uid, point.id).tags == ["Python"]
    assert _state(auth_client, uid)["pending"] == []


def test_resolve_skips_deleted_point(auth_client, svc, uid, project):
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    other = svc.create_point(uid, PointCreate(project_id=project, line="另一件事", tags=["区块链"]))
    data = Database.load_point_library(uid)
    data["pending_tags"]["区块链"]["point_ids"].insert(0, "point-that-was-deleted")
    Database.save_point_library(uid, data)
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    assert svc.get_point(uid, point.id).tags == ["Python"]
    assert svc.get_point(uid, other.id).tags == ["Python"]
    assert _state(auth_client, uid)["pending"] == []


def test_resolve_keeps_default_expression_in_sync(auth_client, svc, uid, project):
    """D1/D4：默认表达是 source of truth，待归位标签处理后默认表达的 tags 必须与点级 tags 一致。"""
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["区块链"]))
    response = auth_client.post(f"/api/tags/{uid}/pending/{quote('区块链')}/resolve", json={"target": "Python"})
    assert response.status_code == 200, response.text
    updated = svc.get_point(uid, point.id)
    assert updated.tags == ["Python"]
    defaults = [e for e in updated.expressions if e.is_default]
    assert len(defaults) == 1
    assert defaults[0].tags == ["Python"]
