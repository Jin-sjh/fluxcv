"""
Resume source API: GET/PUT /api/resumes/{user_id}/{resume_id}/source（变更 resume-editor），
以及保存源码与快照同步/复制/修改/导出的交互。
"""

from fastapi.testclient import TestClient

from app import database
from conftest import TEST_ADMIN_TOKEN
from db_helpers import business_digest, resume_row
from test_resume_snapshot import _PROJECTS, _non_resume_digest, _request, _user

SAVED = "@[name](姓名: 李雷)\n\n::skills\n- Go\n"


def _saved(auth_client, uid, **overrides):
    made = _user(auth_client, uid, _PROJECTS)
    body = _request(made, [(0, [0, 1]), (2, [1])], scenario="campus_recruit", **overrides).model_dump(mode="json", exclude_none=True)
    resp = auth_client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    return uid, made, resp.json()


def _get_source(auth_client, uid, rid):
    return auth_client.get(f"/api/resumes/{uid}/{rid}/source")


def _put_source(auth_client, uid, rid, payload):
    return auth_client.put(f"/api/resumes/{uid}/{rid}/source", json=payload)





# ---------------------------------------------------------------- GET

def test_get_source_generates_from_snapshot_and_is_read_only(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    before = business_digest()
    resp = _get_source(auth_client, uid, snap["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"resume_id", "content"}
    assert body["resume_id"] == snap["id"]
    content = body["content"]
    assert content.startswith("@[name](姓名: 张三)")
    assert "::internship_experience" in content and "清洗数据" in content and "写周报" not in content
    assert business_digest() == before
    assert auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()["updated_at"] == snap["updated_at"]


def test_get_source_old_record_without_markup_field_is_not_rewritten(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    data = database.Database.load_resumes(uid)
    data["resumes"][snap["id"]].pop("markup", None)
    database.Database.save_resumes(uid, data)
    before = resume_row(uid)
    assert before is not None and "markup" not in before["data"]["resumes"][snap["id"]]
    resp = _get_source(auth_client, uid, snap["id"])
    assert resp.status_code == 200 and resp.json()["content"].startswith("@[name](姓名: 张三)")
    assert resume_row(uid) == before
    assert auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()["markup"] is None


def test_get_source_does_not_read_library_or_profile(auth_client, uid, monkeypatch):
    uid, made, snap = _saved(auth_client, uid)

    def boom(*args, **kwargs):
        raise AssertionError("source must only read the snapshot file")

    monkeypatch.setattr(database.Database, "load_point_library", staticmethod(boom))
    monkeypatch.setattr(database.Database, "get_profile", staticmethod(boom))
    assert _get_source(auth_client, uid, snap["id"]).status_code == 200


def test_source_errors_and_isolation(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert _get_source(auth_client, "bad.id", snap["id"]).status_code == 403
    assert _get_source(auth_client, "bad.id", snap["id"]).json()["code"] == "ACCESS_DENIED"
    gone = _get_source(auth_client, uid, "nope")
    assert gone.status_code == 404 and gone.json()["code"] == "RESUME_NOT_FOUND"
    other = _get_source(auth_client, "u_foreign_user01", snap["id"])
    assert other.status_code == 403 and other.json()["code"] == "ACCESS_DENIED"
    assert _put_source(auth_client, "bad.id", snap["id"], {"content": "x"}).status_code == 403
    assert _put_source(auth_client, uid, "nope", {"content": "x"}).status_code == 404
    assert _put_source(auth_client, "u_foreign_user01", snap["id"], {"content": "x"}).status_code == 403


def test_source_requires_admin_token(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    anonymous = TestClient(auth_client.app)
    assert anonymous.get(f"/api/resumes/{uid}/{snap['id']}/source").status_code == 401
    resp = anonymous.put(f"/api/resumes/{uid}/{snap['id']}/source", content="not json",
                         headers={"Content-Type": "application/json"})
    assert resp.status_code == 401
    assert _source_routes_in_openapi(auth_client)


def _source_routes_in_openapi(auth_client):
    paths = auth_client.get("/openapi.json").json()["paths"]
    path = "/api/resumes/{user_id}/{resume_id}/source"
    return path in paths and set(paths[path]) >= {"get", "put"}


# ---------------------------------------------------------------- PUT

def test_put_source_saves_draft_markup_without_touching_other_data(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    modules_before = auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()["modules"]
    other_before = _non_resume_digest()
    resp = _put_source(auth_client, uid, snap["id"], {"content": SAVED})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"resume_id": snap["id"], "content": SAVED}
    assert _non_resume_digest() == other_before
    assert _get_source(auth_client, uid, snap["id"]).json()["content"] == SAVED
    full = auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()
    assert full["markup"] == SAVED
    assert full["modules"] == modules_before
    assert full["updated_at"] != snap["updated_at"]
    row = resume_row(uid)
    assert row is not None
    record = row["data"]["resumes"][snap["id"]]
    assert record["markup"] == SAVED and record["modules"] == modules_before


def test_put_empty_content_is_allowed_and_exports_from_it(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    resp = _put_source(auth_client, uid, snap["id"], {"content": ""})
    assert resp.status_code == 200 and resp.json() == {"resume_id": snap["id"], "content": ""}
    assert _get_source(auth_client, uid, snap["id"]).json()["content"] == ""
    markup = auth_client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "markup"})
    assert markup.status_code == 200 and markup.json()["content"] == ""
    text = auth_client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "text"})
    assert text.status_code == 200 and text.json()["content"] == "\n"


def test_put_source_rejected_for_submitted_and_archived(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    base = f"/api/resumes/{uid}/{snap['id']}"
    assert auth_client.post(f"{base}/submit").status_code == 200
    before = resume_row(uid)
    assert before is not None
    rejected = _put_source(auth_client, uid, snap["id"], {"content": SAVED})
    assert rejected.status_code == 409
    body = rejected.json()
    assert body["code"] == "RESUME_STATUS_CONFLICT"
    assert body["details"] == {"status": "submitted", "action": "source"}
    assert resume_row(uid) == before
    assert auth_client.post(f"{base}/archive").status_code == 200
    archived_before = resume_row(uid)
    archived = _put_source(auth_client, uid, snap["id"], {"content": SAVED})
    assert archived.status_code == 409 and archived.json()["code"] == "RESUME_STATUS_CONFLICT"
    assert archived.json()["details"] == {"status": "archived", "action": "source"}
    assert resume_row(uid) == archived_before


def test_put_source_validation_rejects_bad_bodies_without_changes(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    before = resume_row(uid)
    assert before is not None
    for payload in ({}, {"content": "x", "extra": 1}, {"content": 123}, {"content": "x" * 100001}):
        resp = _put_source(auth_client, uid, snap["id"], payload)
        assert resp.status_code == 422, (payload if len(str(payload)) < 80 else "oversized", resp.text)
    assert resume_row(uid) == before
    assert _put_source(auth_client, uid, snap["id"], {"content": "x" * 100000}).status_code == 200


# ---------------------------------------------------------------- interactions

def test_sync_clears_saved_source(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert _put_source(auth_client, uid, snap["id"], {"content": SAVED}).status_code == 200
    resp = auth_client.post(f"/api/resumes/{uid}/{snap['id']}/sync")
    assert resp.status_code == 200, resp.text
    assert resp.json()["resume"]["markup"] is None
    content = _get_source(auth_client, uid, snap["id"]).json()["content"]
    assert content != SAVED and content.startswith("@[name](姓名: 张三)") and "::internship_experience" in content


def test_copy_preserves_markup_and_missing_markup_stays_none(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    no_markup_copy = auth_client.post(f"/api/resumes/{uid}/{snap['id']}/copy")
    assert no_markup_copy.status_code == 201 and no_markup_copy.json()["markup"] is None
    assert _put_source(auth_client, uid, snap["id"], {"content": SAVED}).status_code == 200
    copied = auth_client.post(f"/api/resumes/{uid}/{snap['id']}/copy")
    assert copied.status_code == 201
    body = copied.json()
    assert body["markup"] == SAVED and body["status"] == "draft"
    assert _get_source(auth_client, uid, body["id"]).json()["content"] == SAVED


def test_patch_does_not_change_saved_source(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert _put_source(auth_client, uid, snap["id"], {"content": SAVED}).status_code == 200
    patched = auth_client.patch(f"/api/resumes/{uid}/{snap['id']}", json={"title": "新标题"})
    assert patched.status_code == 200
    assert patched.json()["markup"] == SAVED and patched.json()["title"] == "新标题"


def test_export_reflects_saved_source(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert _put_source(auth_client, uid, snap["id"], {"content": SAVED}).status_code == 200
    markup = auth_client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "markup"})
    text = auth_client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "text"})
    assert markup.status_code == 200 and markup.json()["content"] == SAVED
    assert text.status_code == 200 and text.json()["content"] == "李雷\n\n专业技能\n- Go\n"


def test_legacy_admin_token_cannot_write(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    anonymous = TestClient(auth_client.app)
    ok = anonymous.put(f"/api/resumes/{uid}/{snap['id']}/source", json={"content": SAVED},
                       headers={"X-Admin-Token": TEST_ADMIN_TOKEN})
    assert ok.status_code == 401
    assert ok.json()["code"] == "UNAUTHORIZED"
