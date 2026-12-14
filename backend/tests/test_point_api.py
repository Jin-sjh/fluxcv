"""
Point library HTTP API (/api/points), change experience-point-library, checkpoint CP2.
"""

import uuid

import pytest

BASE = "/api/points"


@pytest.fixture
def uid():
    return f"u_{uuid.uuid4().hex[:12]}"


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _err(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == "error" and body["code"] == code
    return body


def _project(client, uid, name="校园二手平台"):
    return _ok(client.post(f"{BASE}/{uid}/projects", json={"name": name, "type": "campus"}))


def _point(client, uid, project_id, line="搭建交易撮合流程", **kw):
    return _ok(client.post(f"{BASE}/{uid}", json={"project_id": project_id, "line": line, **kw}))


# ---------------------------------------------------------------- user id and unknown user

def test_api_invalid_user_id(client):
    _err(client.get(f"{BASE}/bad.id/projects"), 400, "INVALID_USER_ID")
    _err(client.get(f"{BASE}/bad.id"), 400, "INVALID_USER_ID")
    _err(client.post(f"{BASE}/bad.id/projects", json={"name": "x"}), 400, "INVALID_USER_ID")


def test_api_unknown_user_is_empty(client, uid):
    assert _ok(client.get(f"{BASE}/{uid}")) == []
    assert _ok(client.get(f"{BASE}/{uid}/projects")) == []


# ---------------------------------------------------------------- projects

def test_api_project_crud(client, uid):
    project = _project(client, uid)
    assert project["id"] and project["type"] == "campus"
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}/projects"))] == [project["id"]]
    updated = _ok(client.patch(f"{BASE}/{uid}/projects/{project['id']}", json={"role": "负责人"}))
    assert updated["role"] == "负责人" and updated["name"] == "校园二手平台"
    assert _ok(client.delete(f"{BASE}/{uid}/projects/{project['id']}")) == {"success": True}
    _err(client.delete(f"{BASE}/{uid}/projects/{project['id']}"), 404, "PROJECT_NOT_FOUND")
    _err(client.patch(f"{BASE}/{uid}/projects/nope", json={"name": "x"}), 404, "PROJECT_NOT_FOUND")


def test_api_project_not_empty(client, uid):
    project = _project(client, uid)
    point = _point(client, uid, project["id"])
    _ok(client.post(f"{BASE}/{uid}/{point['id']}/status", json={"action": "archive"}))
    _err(client.delete(f"{BASE}/{uid}/projects/{project['id']}"), 409, "PROJECT_NOT_EMPTY")


# ---------------------------------------------------------------- points: create, read, update (acceptance 2, 5)

def test_api_create_and_query(client, uid):
    a, b = _project(client, uid, "A"), _project(client, uid, "B")
    p1 = _point(client, uid, a["id"], line="一", tags=["数据分析"], metric="DAU 800+")
    p2 = _point(client, uid, b["id"], line="二", status="draft")
    assert (p1["status"], p1["source"], p1["version"]) == ("confirmed", "human", 1)
    assert _ok(client.get(f"{BASE}/{uid}/{p1['id']}")) == p1
    assert {p["id"] for p in _ok(client.get(f"{BASE}/{uid}"))} == {p1["id"], p2["id"]}
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}", params={"project_id": a["id"]}))] == [p1["id"]]
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}", params={"status": "draft"}))] == [p2["id"]]
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}", params={"tag": "数据分析"}))] == [p1["id"]]


def test_api_create_errors(client, uid):
    _err(client.post(f"{BASE}/{uid}", json={"project_id": "missing", "line": "x"}), 404, "PROJECT_NOT_FOUND")
    project = _project(client, uid)
    assert client.post(f"{BASE}/{uid}", json={"project_id": project["id"], "line": "  "}).status_code == 422
    assert client.get(f"{BASE}/{uid}", params={"status": "bogus"}).status_code == 422
    assert _ok(client.get(f"{BASE}/{uid}")) == []


def test_api_missing_point(client, uid):
    _err(client.get(f"{BASE}/{uid}/nope"), 404, "POINT_NOT_FOUND")
    _err(client.patch(f"{BASE}/{uid}/nope", json={"line": "x"}), 404, "POINT_NOT_FOUND")
    _err(client.delete(f"{BASE}/{uid}/nope"), 404, "POINT_NOT_FOUND")
    _err(client.get(f"{BASE}/{uid}/nope/history"), 404, "POINT_NOT_FOUND")


def test_api_update_versions_and_history(client, uid):
    project = _project(client, uid)
    point = _point(client, uid, project["id"], line="v1")
    _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    v3 = _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v3", "expected_version": 2}))
    assert v3["version"] == 3
    history = _ok(client.get(f"{BASE}/{uid}/{point['id']}/history"))
    assert [h["version"] for h in history] == [1, 2, 3]
    assert [h["snapshot"]["line"] for h in history] == ["v1", "v2", "v3"]
    body = _err(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "x", "expected_version": 2}),
                409, "VERSION_CONFLICT")
    assert body["details"]["current_version"] == 3


def test_api_ai_and_human_sources(client, uid):
    project = _project(client, uid)
    ai_point = _point(client, uid, project["id"], actor="ai", status="confirmed")
    assert (ai_point["status"], ai_point["source"]) == ("suggested", "ai")
    edited = _ok(client.patch(f"{BASE}/{uid}/{ai_point['id']}", json={"line": "人工改过"}))
    assert edited["source"] == "ai_edited_by_human"


# ---------------------------------------------------------------- protection (acceptance 4)

def test_api_ai_cannot_overwrite_or_delete(client, uid):
    project = _project(client, uid)
    human = _point(client, uid, project["id"])
    body = _err(client.patch(f"{BASE}/{uid}/{human['id']}", json={"line": "AI", "actor": "ai"}),
                409, "POINT_PROTECTED")
    assert body["details"]["reason"] == "human_source"
    ai_point = _point(client, uid, project["id"], actor="ai")
    _ok(client.post(f"{BASE}/{uid}/{ai_point['id']}/status", json={"action": "lock"}))
    body = _err(client.patch(f"{BASE}/{uid}/{ai_point['id']}", json={"line": "AI", "actor": "ai"}),
                409, "POINT_PROTECTED")
    assert body["details"]["reason"] == "locked"
    _err(client.delete(f"{BASE}/{uid}/{human['id']}", params={"actor": "ai"}), 409, "POINT_PROTECTED")
    assert _ok(client.get(f"{BASE}/{uid}/{human['id']}"))["version"] == 1
    assert client.delete(f"{BASE}/{uid}/{human['id']}", params={"actor": "robot"}).status_code == 422


def test_api_human_delete(client, uid):
    project = _project(client, uid)
    point = _point(client, uid, project["id"])
    assert _ok(client.delete(f"{BASE}/{uid}/{point['id']}")) == {"success": True}
    _err(client.get(f"{BASE}/{uid}/{point['id']}"), 404, "POINT_NOT_FOUND")
    _err(client.get(f"{BASE}/{uid}/{point['id']}/history"), 404, "POINT_NOT_FOUND")


# ---------------------------------------------------------------- status, archive (acceptance 6)

def test_api_status_and_archive(client, uid):
    project = _project(client, uid)
    point = _point(client, uid, project["id"])
    url = f"{BASE}/{uid}/{point['id']}/status"
    _err(client.post(url, json={"action": "unlock"}), 409, "INVALID_STATUS_TRANSITION")
    _err(client.post(url, json={"action": "lock", "actor": "ai"}), 409, "POINT_PROTECTED")
    _ok(client.post(url, json={"action": "lock"}))
    archived = _ok(client.post(url, json={"action": "archive"}))
    assert archived["status"] == "archived"
    assert _ok(client.get(f"{BASE}/{uid}")) == []
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}", params={"status": "archived"}))] == [point["id"]]
    restored = _ok(client.post(url, json={"action": "restore"}))
    assert restored["status"] == "locked" and restored["line"] == point["line"]
    assert len(_ok(client.get(f"{BASE}/{uid}/{point['id']}/history"))) == 4
    assert client.post(url, json={"action": "delete"}).status_code == 422


# ---------------------------------------------------------------- rollback (acceptance 3)

def test_api_rollback(client, uid):
    project = _project(client, uid)
    point = _point(client, uid, project["id"], line="v1")
    _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v3"}))
    rolled = _ok(client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 1}))
    assert rolled["line"] == "v1" and rolled["version"] == 4
    assert [h["version"] for h in _ok(client.get(f"{BASE}/{uid}/{point['id']}/history"))] == [1, 2, 3, 4]
    _err(client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 9}), 404, "VERSION_NOT_FOUND")
    _err(client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 1, "actor": "ai"}),
         409, "POINT_PROTECTED")


# ---------------------------------------------------------------- persistence (acceptance 9)

def test_api_data_survives_reload(client, uid):
    from app.modules.point_library import PointLibraryService

    project = _project(client, uid)
    point = _point(client, uid, project["id"])
    _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    fresh = PointLibraryService()
    assert fresh.get_point(uid, point["id"]).line == "v2"
    assert [h.version for h in fresh.get_history(uid, point["id"])] == [1, 2]
    assert [p.id for p in fresh.list_projects(uid)] == [project["id"]]


# ---------------------------------------------------------------- 2.2 delete_user also deletes the point library

def test_delete_user_removes_point_library(client, uid):
    from app import database

    assert _ok(client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "删"}}))
    project = _project(client, uid)
    _point(client, uid, project["id"])
    assert (database.DATA_DIR / "point_library" / f"{uid}.json").exists()
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}
    assert not (database.DATA_DIR / "point_library" / f"{uid}.json").exists()
    assert _ok(client.get(f"{BASE}/{uid}")) == []
    assert _ok(client.get(f"{BASE}/{uid}/projects")) == []


def test_delete_user_unknown_user_unchanged(client, uid):
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


def test_delete_user_invalid_id_touches_no_point_library(client):
    import asyncio

    from app import database
    from app.database import Database

    folder = database.DATA_DIR / "point_library"
    folder.mkdir(parents=True, exist_ok=True)
    keep = folder / "keep_me.json"
    keep.write_text("{}", encoding="utf-8")
    decoy = database.DATA_DIR / "x.json"
    decoy.write_text("{}", encoding="utf-8")
    bad_ids = [r"..\x", "../x", "bad.id"]
    for bad in bad_ids:
        assert asyncio.run(Database.delete_user(bad)) is True
    assert keep.exists() and decoy.exists()


# ---------------------------------------------------------------- change resume-snapshot 1.3: delete_user also deletes resumes

def test_delete_user_removes_resume_snapshots(client, uid):
    from app import database
    from app.database import Database

    other = uid + "_other"
    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {}}})
    Database.save_resumes(other, {"schema_version": 1, "user_id": other, "resumes": {"r-2": {}}})
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}
    assert not (database.DATA_DIR / "resumes" / f"{uid}.json").exists()
    assert (database.DATA_DIR / "resumes" / f"{other}.json").exists()


def test_delete_user_removes_resumes_even_when_point_library_deletion_fails(client, uid, monkeypatch):
    from app import database
    from app.database import Database

    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {}}})

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_point_library", staticmethod(locked))
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}
    assert not (database.DATA_DIR / "resumes" / f"{uid}.json").exists()


def test_delete_user_survives_a_resume_file_that_cannot_be_removed(client, uid, monkeypatch):
    from app.database import Database

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_resumes", staticmethod(locked))
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


def test_delete_user_invalid_id_touches_no_resume_files(client):
    import asyncio

    from app import database
    from app.database import Database

    folder = database.DATA_DIR / "resumes"
    folder.mkdir(parents=True, exist_ok=True)
    keep = folder / "keep_me.json"
    keep.write_text("{}", encoding="utf-8")
    for bad in [r"..\x", "../x", "bad.id"]:
        assert asyncio.run(Database.delete_user(bad)) is True
    assert keep.exists()


# ---------------------------------------------------------------- code review fixes

def test_api_empty_patch_is_not_a_write(client, uid):
    """Review item 2: a PATCH that changes nothing must not bump the version or claim the point for a human."""
    project = _project(client, uid)
    point = _point(client, uid, project["id"], actor="ai")
    for body in ({}, {"line": None, "tags": None, "project_id": None}):
        same = _ok(client.patch(f"{BASE}/{uid}/{point['id']}", json=body))
        assert (same["version"], same["source"]) == (1, "ai")
    assert len(_ok(client.get(f"{BASE}/{uid}/{point['id']}/history"))) == 1


def test_api_tag_filter_ignores_surrounding_spaces(client, uid):
    """Review item 3."""
    project = _project(client, uid)
    point = _point(client, uid, project["id"], tags=["数据分析"])
    assert [p["id"] for p in _ok(client.get(f"{BASE}/{uid}", params={"tag": " 数据分析 "}))] == [point["id"]]
    assert len(_ok(client.get(f"{BASE}/{uid}", params={"tag": "  "}))) == 1


def test_delete_user_survives_locked_point_library_file(client, uid, monkeypatch):
    """Review item 6: a point library file that cannot be removed must not turn the delete into a 500."""
    from app.database import Database

    _project(client, uid)

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_point_library", staticmethod(locked))
    assert _ok(client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


# ---------------------------------------------------------------- change resume-structure 1.1: six project types

def test_api_project_type_work_and_research(client, uid):
    project = _ok(client.post(f"{BASE}/{uid}/projects", json={"name": "某公司", "type": "work"}))
    assert project["type"] == "work"
    updated = _ok(client.patch(f"{BASE}/{uid}/projects/{project['id']}", json={"type": "research"}))
    assert updated["type"] == "research"
    assert [p["type"] for p in _ok(client.get(f"{BASE}/{uid}/projects"))] == ["research"]


def test_api_project_type_rejects_unknown(client, uid):
    assert client.post(f"{BASE}/{uid}/projects", json={"name": "x", "type": "job"}).status_code == 422
    assert _ok(client.get(f"{BASE}/{uid}/projects")) == []
