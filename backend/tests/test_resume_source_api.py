"""
Resume source API: GET/PUT /api/resumes/{user_id}/{resume_id}/source（变更 resume-editor），
以及保存源码与快照同步/复制/修改/导出的交互。
"""

import json

from fastapi.testclient import TestClient

from app import database
from conftest import TEST_ADMIN_TOKEN
from test_resume_snapshot import _PROJECTS, _digest, _request, _uid, _user

SAVED = "@[name](姓名: 李雷)\n\n::skills\n- Go\n"


def _saved(client, **overrides):
    uid = _uid()
    made = _user(client, uid, _PROJECTS)
    body = _request(made, [(0, [0, 1]), (2, [1])], scenario="campus_recruit", **overrides).model_dump(mode="json", exclude_none=True)
    resp = client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    return uid, made, resp.json()


def _get_source(client, uid, rid):
    return client.get(f"/api/resumes/{uid}/{rid}/source")


def _put_source(client, uid, rid, payload):
    return client.put(f"/api/resumes/{uid}/{rid}/source", json=payload)


def _resume_path(uid):
    return database.DATA_DIR / "resumes" / f"{uid}.json"


def _non_resume_digest():
    return {k: v for k, v in _digest().items() if not k.replace("\\", "/").startswith("resumes/")}


# ---------------------------------------------------------------- GET

def test_get_source_generates_from_snapshot_and_is_read_only(client):
    uid, made, snap = _saved(client)
    before = _digest()
    resp = _get_source(client, uid, snap["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"resume_id", "content"}
    assert body["resume_id"] == snap["id"]
    content = body["content"]
    assert content.startswith("@[name](姓名: 张三)")
    assert "::internship_experience" in content and "清洗数据" in content and "写周报" not in content
    assert _digest() == before
    assert client.get(f"/api/resumes/{uid}/{snap['id']}").json()["updated_at"] == snap["updated_at"]


def test_get_source_old_record_without_markup_field_is_not_rewritten(client):
    uid, made, snap = _saved(client)
    path = _resume_path(uid)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["resumes"][snap["id"]].pop("markup", None)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    before = path.read_bytes()
    resp = _get_source(client, uid, snap["id"])
    assert resp.status_code == 200 and resp.json()["content"].startswith("@[name](姓名: 张三)")
    assert path.read_bytes() == before
    assert client.get(f"/api/resumes/{uid}/{snap['id']}").json()["markup"] is None


def test_get_source_does_not_read_library_or_profile(client, monkeypatch):
    uid, made, snap = _saved(client)

    def boom(*args, **kwargs):
        raise AssertionError("source must only read the snapshot file")

    monkeypatch.setattr(database.Database, "load_point_library", staticmethod(boom))
    monkeypatch.setattr(database.Database, "get_profile", staticmethod(boom))
    assert _get_source(client, uid, snap["id"]).status_code == 200


def test_source_errors_and_isolation(client):
    uid, made, snap = _saved(client)
    assert _get_source(client, "bad.id", snap["id"]).status_code == 400
    assert _get_source(client, "bad.id", snap["id"]).json()["code"] == "INVALID_USER_ID"
    gone = _get_source(client, uid, "nope")
    assert gone.status_code == 404 and gone.json()["code"] == "RESUME_NOT_FOUND"
    other = _get_source(client, _uid(), snap["id"])
    assert other.status_code == 404 and other.json()["code"] == "RESUME_NOT_FOUND"
    assert _put_source(client, "bad.id", snap["id"], {"content": "x"}).status_code == 400
    assert _put_source(client, uid, "nope", {"content": "x"}).status_code == 404
    assert _put_source(client, _uid(), snap["id"], {"content": "x"}).status_code == 404


def test_source_requires_admin_token(client):
    uid, made, snap = _saved(client)
    anonymous = TestClient(client.app)
    assert anonymous.get(f"/api/resumes/{uid}/{snap['id']}/source").status_code == 401
    resp = anonymous.put(f"/api/resumes/{uid}/{snap['id']}/source", content="not json",
                         headers={"Content-Type": "application/json"})
    assert resp.status_code == 401
    assert _source_routes_in_openapi(client)


def _source_routes_in_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]
    path = "/api/resumes/{user_id}/{resume_id}/source"
    return path in paths and set(paths[path]) >= {"get", "put"}


# ---------------------------------------------------------------- PUT

def test_put_source_saves_draft_markup_without_touching_other_data(client):
    uid, made, snap = _saved(client)
    modules_before = client.get(f"/api/resumes/{uid}/{snap['id']}").json()["modules"]
    other_before = _non_resume_digest()
    resp = _put_source(client, uid, snap["id"], {"content": SAVED})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"resume_id": snap["id"], "content": SAVED}
    assert _non_resume_digest() == other_before
    assert _get_source(client, uid, snap["id"]).json()["content"] == SAVED
    full = client.get(f"/api/resumes/{uid}/{snap['id']}").json()
    assert full["markup"] == SAVED
    assert full["modules"] == modules_before
    assert full["updated_at"] != snap["updated_at"]


def test_put_empty_content_is_allowed_and_exports_from_it(client):
    uid, made, snap = _saved(client)
    resp = _put_source(client, uid, snap["id"], {"content": ""})
    assert resp.status_code == 200 and resp.json() == {"resume_id": snap["id"], "content": ""}
    assert _get_source(client, uid, snap["id"]).json()["content"] == ""
    markup = client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "markup"})
    assert markup.status_code == 200 and markup.json()["content"] == ""
    text = client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "text"})
    assert text.status_code == 200 and text.json()["content"] == "\n"


def test_put_source_rejected_for_submitted_and_archived(client):
    uid, made, snap = _saved(client)
    base = f"/api/resumes/{uid}/{snap['id']}"
    assert client.post(f"{base}/submit").status_code == 200
    before = _resume_path(uid).read_bytes()
    rejected = _put_source(client, uid, snap["id"], {"content": SAVED})
    assert rejected.status_code == 409
    body = rejected.json()
    assert body["code"] == "RESUME_STATUS_CONFLICT"
    assert body["details"] == {"status": "submitted", "action": "source"}
    assert _resume_path(uid).read_bytes() == before
    assert client.post(f"{base}/archive").status_code == 200
    archived = _put_source(client, uid, snap["id"], {"content": SAVED})
    assert archived.status_code == 409 and archived.json()["code"] == "RESUME_STATUS_CONFLICT"
    assert archived.json()["details"] == {"status": "archived", "action": "source"}


def test_put_source_validation_rejects_bad_bodies_without_changes(client):
    uid, made, snap = _saved(client)
    before = _resume_path(uid).read_bytes()
    for payload in ({}, {"content": "x", "extra": 1}, {"content": 123}, {"content": "x" * 100001}):
        resp = _put_source(client, uid, snap["id"], payload)
        assert resp.status_code == 422, (payload if len(str(payload)) < 80 else "oversized", resp.text)
    assert _resume_path(uid).read_bytes() == before
    assert _put_source(client, uid, snap["id"], {"content": "x" * 100000}).status_code == 200


# ---------------------------------------------------------------- interactions

def test_sync_clears_saved_source(client):
    uid, made, snap = _saved(client)
    assert _put_source(client, uid, snap["id"], {"content": SAVED}).status_code == 200
    resp = client.post(f"/api/resumes/{uid}/{snap['id']}/sync")
    assert resp.status_code == 200, resp.text
    assert resp.json()["resume"]["markup"] is None
    content = _get_source(client, uid, snap["id"]).json()["content"]
    assert content != SAVED and content.startswith("@[name](姓名: 张三)") and "::internship_experience" in content


def test_copy_preserves_markup_and_missing_markup_stays_none(client):
    uid, made, snap = _saved(client)
    no_markup_copy = client.post(f"/api/resumes/{uid}/{snap['id']}/copy")
    assert no_markup_copy.status_code == 201 and no_markup_copy.json()["markup"] is None
    assert _put_source(client, uid, snap["id"], {"content": SAVED}).status_code == 200
    copied = client.post(f"/api/resumes/{uid}/{snap['id']}/copy")
    assert copied.status_code == 201
    body = copied.json()
    assert body["markup"] == SAVED and body["status"] == "draft"
    assert _get_source(client, uid, body["id"]).json()["content"] == SAVED


def test_patch_does_not_change_saved_source(client):
    uid, made, snap = _saved(client)
    assert _put_source(client, uid, snap["id"], {"content": SAVED}).status_code == 200
    patched = client.patch(f"/api/resumes/{uid}/{snap['id']}", json={"title": "新标题"})
    assert patched.status_code == 200
    assert patched.json()["markup"] == SAVED and patched.json()["title"] == "新标题"


def test_export_reflects_saved_source(client):
    uid, made, snap = _saved(client)
    assert _put_source(client, uid, snap["id"], {"content": SAVED}).status_code == 200
    markup = client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "markup"})
    text = client.get(f"/api/resumes/{uid}/{snap['id']}/export", params={"format": "text"})
    assert markup.status_code == 200 and markup.json()["content"] == SAVED
    assert text.status_code == 200 and text.json()["content"] == "李雷\n\n专业技能\n- Go\n"


def test_admin_token_still_required_for_write(client):
    uid, made, snap = _saved(client)
    anonymous = TestClient(client.app)
    ok = anonymous.put(f"/api/resumes/{uid}/{snap['id']}/source", json={"content": SAVED},
                       headers={"X-Admin-Token": TEST_ADMIN_TOKEN})
    assert ok.status_code == 200
