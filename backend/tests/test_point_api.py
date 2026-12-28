"""
Point library HTTP API (/api/points), change experience-point-library, checkpoint CP2.
"""

import pytest

BASE = "/api/points"


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _err(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == "error" and body["code"] == code
    return body


def _project(auth_client, uid, name="校园二手平台"):
    return _ok(auth_client.post(f"{BASE}/{uid}/projects", json={"name": name, "type": "campus"}))


def _point(auth_client, uid, project_id, line="搭建交易撮合流程", **kw):
    return _ok(auth_client.post(f"{BASE}/{uid}", json={"project_id": project_id, "line": line, **kw}))


# ---------------------------------------------------------------- user id and unknown user

def test_api_invalid_user_id(auth_client):
    _err(auth_client.get(f"{BASE}/bad.id/projects"), 403, "ACCESS_DENIED")
    _err(auth_client.get(f"{BASE}/bad.id"), 403, "ACCESS_DENIED")
    _err(auth_client.post(f"{BASE}/bad.id/projects", json={"name": "x"}), 403, "ACCESS_DENIED")


def test_api_unknown_user_is_empty(auth_client, uid):
    assert _ok(auth_client.get(f"{BASE}/{uid}")) == []
    assert _ok(auth_client.get(f"{BASE}/{uid}/projects")) == []


def test_api_case_variant_user_id_is_isolated(auth_client, uid):
    """change user-auth: an id differing only in case is a different identity (403, no row)."""
    from db_helpers import point_library_row

    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], line="自己的点")
    variant = uid.swapcase()
    _err(auth_client.get(f"{BASE}/{variant}"), 403, "ACCESS_DENIED")
    _err(auth_client.get(f"{BASE}/{variant}/projects"), 403, "ACCESS_DENIED")
    _err(auth_client.post(f"{BASE}/{variant}/projects", json={"name": "x"}), 403, "ACCESS_DENIED")
    assert point_library_row(uid) is not None
    assert point_library_row(variant) is None
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}"))] == [point["id"]]
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}/projects"))] == [project["id"]]


# ---------------------------------------------------------------- projects

def test_api_project_crud(auth_client, uid):
    project = _project(auth_client, uid)
    assert project["id"] and project["type"] == "campus"
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}/projects"))] == [project["id"]]
    updated = _ok(auth_client.patch(f"{BASE}/{uid}/projects/{project['id']}", json={"role": "负责人"}))
    assert updated["role"] == "负责人" and updated["name"] == "校园二手平台"
    assert _ok(auth_client.delete(f"{BASE}/{uid}/projects/{project['id']}")) == {"success": True}
    _err(auth_client.delete(f"{BASE}/{uid}/projects/{project['id']}"), 404, "PROJECT_NOT_FOUND")
    _err(auth_client.patch(f"{BASE}/{uid}/projects/nope", json={"name": "x"}), 404, "PROJECT_NOT_FOUND")


def test_api_project_not_empty(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    _ok(auth_client.post(f"{BASE}/{uid}/{point['id']}/status", json={"action": "archive"}))
    _err(auth_client.delete(f"{BASE}/{uid}/projects/{project['id']}"), 409, "PROJECT_NOT_EMPTY")


# ---------------------------------------------------------------- points: create, read, update (acceptance 2, 5)

def test_api_create_and_query(auth_client, uid):
    a, b = _project(auth_client, uid, "A"), _project(auth_client, uid, "B")
    p1 = _point(auth_client, uid, a["id"], line="一", tags=["数据分析"], metric="DAU 800+")
    p2 = _point(auth_client, uid, b["id"], line="二", status="draft")
    assert (p1["status"], p1["source"], p1["version"]) == ("confirmed", "human", 1)
    assert _ok(auth_client.get(f"{BASE}/{uid}/{p1['id']}")) == p1
    assert {p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}"))} == {p1["id"], p2["id"]}
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"project_id": a["id"]}))] == [p1["id"]]
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"status": "draft"}))] == [p2["id"]]
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"tag": "数据分析"}))] == [p1["id"]]


def test_api_create_errors(auth_client, uid):
    _err(auth_client.post(f"{BASE}/{uid}", json={"project_id": "missing", "line": "x"}), 404, "PROJECT_NOT_FOUND")
    project = _project(auth_client, uid)
    assert auth_client.post(f"{BASE}/{uid}", json={"project_id": project["id"], "line": "  "}).status_code == 422
    assert auth_client.get(f"{BASE}/{uid}", params={"status": "bogus"}).status_code == 422
    assert _ok(auth_client.get(f"{BASE}/{uid}")) == []


def test_api_missing_point(auth_client, uid):
    _err(auth_client.get(f"{BASE}/{uid}/nope"), 404, "POINT_NOT_FOUND")
    _err(auth_client.patch(f"{BASE}/{uid}/nope", json={"line": "x"}), 404, "POINT_NOT_FOUND")
    _err(auth_client.delete(f"{BASE}/{uid}/nope"), 404, "POINT_NOT_FOUND")
    _err(auth_client.get(f"{BASE}/{uid}/nope/history"), 404, "POINT_NOT_FOUND")


def test_api_update_versions_and_history(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], line="v1")
    _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    v3 = _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v3", "expected_version": 2}))
    assert v3["version"] == 3
    history = _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"))
    assert [h["version"] for h in history] == [1, 2, 3]
    assert [h["snapshot"]["line"] for h in history] == ["v1", "v2", "v3"]
    body = _err(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "x", "expected_version": 2}),
                409, "VERSION_CONFLICT")
    assert body["details"]["current_version"] == 3


def test_api_ai_and_human_sources(auth_client, uid):
    project = _project(auth_client, uid)
    ai_point = _point(auth_client, uid, project["id"], actor="ai", status="confirmed")
    assert (ai_point["status"], ai_point["source"]) == ("suggested", "ai")
    edited = _ok(auth_client.patch(f"{BASE}/{uid}/{ai_point['id']}", json={"line": "人工改过"}))
    assert edited["source"] == "ai_edited_by_human"


# ---------------------------------------------------------------- protection (acceptance 4)

def test_api_ai_cannot_overwrite_or_delete(auth_client, uid):
    project = _project(auth_client, uid)
    human = _point(auth_client, uid, project["id"])
    body = _err(auth_client.patch(f"{BASE}/{uid}/{human['id']}", json={"line": "AI", "actor": "ai"}),
                409, "POINT_PROTECTED")
    assert body["details"]["reason"] == "human_source"
    ai_point = _point(auth_client, uid, project["id"], actor="ai")
    _ok(auth_client.post(f"{BASE}/{uid}/{ai_point['id']}/status", json={"action": "lock"}))
    body = _err(auth_client.patch(f"{BASE}/{uid}/{ai_point['id']}", json={"line": "AI", "actor": "ai"}),
                409, "POINT_PROTECTED")
    assert body["details"]["reason"] == "locked"
    _err(auth_client.delete(f"{BASE}/{uid}/{human['id']}", params={"actor": "ai"}), 409, "POINT_PROTECTED")
    assert _ok(auth_client.get(f"{BASE}/{uid}/{human['id']}"))["version"] == 1
    assert auth_client.delete(f"{BASE}/{uid}/{human['id']}", params={"actor": "robot"}).status_code == 422


def test_api_human_delete(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    assert _ok(auth_client.delete(f"{BASE}/{uid}/{point['id']}")) == {"success": True}
    _err(auth_client.get(f"{BASE}/{uid}/{point['id']}"), 404, "POINT_NOT_FOUND")
    _err(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"), 404, "POINT_NOT_FOUND")


# ---------------------------------------------------------------- status, archive (acceptance 6)

def test_api_status_and_archive(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    url = f"{BASE}/{uid}/{point['id']}/status"
    _err(auth_client.post(url, json={"action": "unlock"}), 409, "INVALID_STATUS_TRANSITION")
    _err(auth_client.post(url, json={"action": "lock", "actor": "ai"}), 409, "POINT_PROTECTED")
    _ok(auth_client.post(url, json={"action": "lock"}))
    archived = _ok(auth_client.post(url, json={"action": "archive"}))
    assert archived["status"] == "archived"
    assert _ok(auth_client.get(f"{BASE}/{uid}")) == []
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"status": "archived"}))] == [point["id"]]
    restored = _ok(auth_client.post(url, json={"action": "restore"}))
    assert restored["status"] == "locked" and restored["line"] == point["line"]
    assert len(_ok(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"))) == 4
    assert auth_client.post(url, json={"action": "delete"}).status_code == 422


# ---------------------------------------------------------------- rollback (acceptance 3)

def test_api_rollback(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], line="v1")
    _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v3"}))
    rolled = _ok(auth_client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 1}))
    assert rolled["line"] == "v1" and rolled["version"] == 4
    assert [h["version"] for h in _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"))] == [1, 2, 3, 4]
    _err(auth_client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 9}), 404, "VERSION_NOT_FOUND")
    _err(auth_client.post(f"{BASE}/{uid}/{point['id']}/rollback", json={"version": 1, "actor": "ai"}),
         409, "POINT_PROTECTED")


# ---------------------------------------------------------------- persistence (acceptance 9)

def test_api_data_survives_reload(auth_client, uid):
    from app.modules.point_library import PointLibraryService

    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "v2"}))
    fresh = PointLibraryService()
    assert fresh.get_point(uid, point["id"]).line == "v2"
    assert [h.version for h in fresh.get_history(uid, point["id"])] == [1, 2]
    assert [p.id for p in fresh.list_projects(uid)] == [project["id"]]


# ---------------------------------------------------------------- 2.2 delete_user also deletes the point library

def test_delete_user_removes_point_library(auth_client, uid):
    from app.database import Database
    from db_helpers import account_rows, backup_rows, point_library_row, resume_row

    assert _ok(auth_client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "删"}}))
    project = _project(auth_client, uid)
    _point(auth_client, uid, project["id"])
    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {}})
    other = uid + "_other"
    Database.save_point_library(other, {"user_id": other, "points": {}})
    Database.save_resumes(other, {"schema_version": 1, "user_id": other, "resumes": {}})
    account_count_before = len(account_rows())
    assert point_library_row(uid) is not None and resume_row(uid) is not None
    assert Database.backup_point_library(uid) is not None
    backups_before = backup_rows(uid)
    assert len(backups_before) == 1

    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}

    assert point_library_row(uid) is None
    assert resume_row(uid) is None
    assert point_library_row(other) is not None and resume_row(other) is not None
    assert backup_rows(uid) == backups_before
    assert len(account_rows()) == account_count_before
    assert _ok(auth_client.get(f"{BASE}/{uid}")) == []
    assert _ok(auth_client.get(f"{BASE}/{uid}/projects")) == []


def test_delete_user_unknown_user_unchanged(auth_client, uid):
    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


def test_delete_user_invalid_id_touches_no_point_library():
    import asyncio

    from app.database import Database
    from app.db.connection import get_connection
    from db_helpers import point_library_row

    with get_connection() as connection:
        for key in ("keep_me", r"..\x", "../x", "bad.id"):
            connection.execute(
                "INSERT INTO point_libraries (user_id, data) VALUES (%s, '{}'::jsonb)",
                (key,),
            )
    for bad in [r"..\x", "../x", "bad.id"]:
        assert asyncio.run(Database.delete_user(bad)) is True
    for key in ("keep_me", r"..\x", "../x", "bad.id"):
        assert point_library_row(key) is not None


# ---------------------------------------------------------------- change resume-snapshot 1.3: delete_user also deletes resumes

def test_delete_user_removes_resume_snapshots(auth_client, uid):
    from app.database import Database
    from db_helpers import resume_row

    other = uid + "_other"
    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {}}})
    Database.save_resumes(other, {"schema_version": 1, "user_id": other, "resumes": {"r-2": {}}})
    assert resume_row(uid) is not None and resume_row(other) is not None
    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}
    assert resume_row(uid) is None
    assert resume_row(other)["data"] == {
        "schema_version": 1, "user_id": other, "resumes": {"r-2": {}}
    }


def test_delete_user_removes_resumes_even_when_point_library_deletion_fails(auth_client, uid, monkeypatch):
    from app.database import Database
    from db_helpers import resume_row

    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {}}})

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_point_library", staticmethod(locked))
    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}
    assert resume_row(uid) is None


def test_delete_user_survives_a_resume_file_that_cannot_be_removed(auth_client, uid, monkeypatch):
    from app.database import Database

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_resumes", staticmethod(locked))
    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


def test_delete_user_invalid_id_touches_no_resume_files():
    import asyncio

    from app.database import Database
    from app.db.connection import get_connection
    from db_helpers import resume_row

    with get_connection() as connection:
        for key in ("keep_me", r"..\x", "../x", "bad.id"):
            connection.execute(
                "INSERT INTO resume_snapshots (user_id, data) VALUES (%s, '{}'::jsonb)",
                (key,),
            )
    for bad in [r"..\x", "../x", "bad.id"]:
        assert asyncio.run(Database.delete_user(bad)) is True
    for key in ("keep_me", r"..\x", "../x", "bad.id"):
        assert resume_row(key) is not None


# ---------------------------------------------------------------- code review fixes

def test_api_empty_patch_is_not_a_write(auth_client, uid):
    """Review item 2: a PATCH that changes nothing must not bump the version or claim the point for a human."""
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], actor="ai")
    for body in ({}, {"line": None, "tags": None, "project_id": None}):
        same = _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json=body))
        assert (same["version"], same["source"]) == (1, "ai")
    assert len(_ok(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"))) == 1


def test_api_tag_filter_ignores_surrounding_spaces(auth_client, uid):
    """Review item 3."""
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], tags=["数据分析"])
    assert [p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"tag": " 数据分析 "}))] == [point["id"]]
    assert len(_ok(auth_client.get(f"{BASE}/{uid}", params={"tag": "  "}))) == 1


def test_delete_user_survives_locked_point_library_file(auth_client, uid, monkeypatch):
    """Review item 6: a point library file that cannot be removed must not turn the delete into a 500."""
    from app.database import Database

    _project(auth_client, uid)

    def locked(user_id):
        raise PermissionError("file in use")

    monkeypatch.setattr(Database, "delete_point_library", staticmethod(locked))
    assert _ok(auth_client.delete(f"/api/profile/{uid}")) == {"success": True, "user_id": uid}


# ---------------------------------------------------------------- change resume-structure 1.1: six project types

def test_api_project_type_work_and_research(auth_client, uid):
    project = _ok(auth_client.post(f"{BASE}/{uid}/projects", json={"name": "某公司", "type": "work"}))
    assert project["type"] == "work"
    updated = _ok(auth_client.patch(f"{BASE}/{uid}/projects/{project['id']}", json={"type": "research"}))
    assert updated["type"] == "research"
    assert [p["type"] for p in _ok(auth_client.get(f"{BASE}/{uid}/projects"))] == ["research"]


def test_api_project_type_rejects_unknown(auth_client, uid):
    assert auth_client.post(f"{BASE}/{uid}/projects", json={"name": "x", "type": "job"}).status_code == 422
    assert _ok(auth_client.get(f"{BASE}/{uid}/projects")) == []
