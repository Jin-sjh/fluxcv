"""
Resume export (source markup and plain text), change resume-editor.

The renderer is a pure function over a ResumeSnapshot, so most tests build snapshots in code.
No test reaches an LLM; all data goes into the PostgreSQL test database set up by conftest.py.
"""

import pytest
from pydantic import ValidationError

from app.models import ResumeModule, ResumeSnapshot
from app.models.resume_export import ResumeExport
from app.modules.resume_export import render as r
from test_resume_source import (
    GOLDEN_SOURCE,
    GOLDEN_TEXT,
    _basic,
    _education,
    _experience,
    _golden_snapshot,
    _point,
    _project,
    _snap,
)

# ---------------------------------------------------------------- model


def test_export_model():
    ok = ResumeExport(resume_id="r-1", format="markup", content="x")
    assert ok.model_dump() == {"resume_id": "r-1", "format": "markup", "content": "x"}
    assert ResumeExport(resume_id="r-1", format="text", content="").format == "text"
    with pytest.raises(ValidationError):
        ResumeExport(resume_id="r-1", format="pdf", content="x")


def test_snapshot_markup_defaults_to_none_and_old_records_still_parse():
    assert _golden_snapshot().markup is None
    old = _golden_snapshot().model_dump(mode="json")
    old.pop("markup", None)
    restored = ResumeSnapshot(**old)
    assert restored.markup is None


# ---------------------------------------------------------------- markup


def test_markup_golden_text():
    assert r.render_markup(_golden_snapshot()) == GOLDEN_SOURCE


def test_markup_is_deterministic_and_ends_with_one_newline():
    snap = _golden_snapshot()
    a, b = r.render_markup(snap), r.render_markup(snap)
    assert a == b and a.endswith("\n") and not a.endswith("\n\n")


def test_markup_returns_saved_markup_verbatim():
    saved = "@[name](姓名: 李雷)\n\n::skills\n- Go\n"
    snap = _golden_snapshot().model_copy(update={"markup": saved})
    assert r.render_markup(snap) == saved
    assert r.render_text(snap) == "李雷\n\n专业技能\n- Go\n"


def test_markup_generated_when_markup_is_none():
    snap = _golden_snapshot()
    assert snap.markup is None
    assert r.render_markup(snap) == GOLDEN_SOURCE


def test_markup_modules_keep_snapshot_order_and_basic_info_is_not_a_section():
    text = r.render_markup(_golden_snapshot())
    assert [l for l in text.split("\n") if l.startswith("::")] == [
        "::education 教育背景", "::internship_experience", "::skills"]
    assert "基本信息" not in text and text.count("张明") == 1 and text.count("13800138001") == 1
    reordered = _snap(ResumeModule(key="skills", title="专业技能", content=["SQL"]), _education())
    assert [l for l in r.render_markup(reordered).split("\n") if l.startswith("::")] == [
        "::skills", "::education 教育背景"]


def test_markup_points_are_listed_in_order_verbatim_and_metric_is_not_added():
    text = r.render_markup(_snap(_experience(_project(), [_point("b", "第二条", metric="GMV+30%"), _point("a", "第一条")])))
    bullets = [l for l in text.split("\n") if l.startswith("- ")]
    assert bullets == ["- 第二条", "- 第一条"] and "GMV" not in text


def test_markup_unknown_and_malformed_modules_are_skipped():
    text = r.render_markup(_snap(
        ResumeModule.model_construct(key="future_module", title="未来", content=["x"]),
        ResumeModule(key="internship_experience", title="实习", content="not a list"),
        ResumeModule(key="education", title="教育", content=[None, 3]),
        ResumeModule(key="skills", title="技能", content=["SQL"])))
    assert "未来" not in text and "::internship_experience" not in text and "::education" not in text
    assert "::skills" in text


# ---------------------------------------------------------------- plain text


def test_text_golden():
    assert r.render_text(_golden_snapshot()) == GOLDEN_TEXT


def test_text_has_no_markup_symbols_or_tags():
    text = r.render_text(_golden_snapshot())
    assert "**" not in text and "@[" not in text and "::" not in text
    assert not any(l.startswith("#") for l in text.split("\n"))
    assert "<!--" not in text and "-->" not in text and "\n---" not in text


def test_render_dispatches_on_format():
    snap = _golden_snapshot()
    assert r.render(snap, "markup") == r.render_markup(snap)
    assert r.render(snap, "text") == r.render_text(snap)
    with pytest.raises(ValueError):
        r.render(snap, "pdf")


def test_empty_snapshot_exports_a_single_newline():
    snap = _snap(position="")
    assert r.render_markup(snap) == "\n"
    assert r.render_text(snap) == "\n"


def test_text_is_deterministic_and_ends_with_one_newline():
    snap = _golden_snapshot()
    a, b = r.render_text(snap), r.render_text(snap)
    assert a == b and a.endswith("\n") and not a.endswith("\n\n")


def test_text_never_has_marker_lines_even_when_user_text_looks_like_markers():
    snap = _snap(
        _basic(name="# a"),
        _experience(_project(name="---", organization="", role="", time=""), [_point("a", "x")], title="# x\n---"),
        ResumeModule(key="education", title="- 教育", content=[{"school": "#学校", "major": "", "degree": "", "time": ""}]),
        _experience(_project(name="x", organization="", role="a -->", time=""), [_point("b", "y")], key="work_experience", title="工作"),
        position="---")
    text = r.render_text(snap)
    lines = text.split("\n")
    assert not any(l.startswith("#") or l == "---" or l.startswith("--") for l in lines)
    assert "-->" not in text and "<!--" not in text
    assert lines[0] == "\\# a" and "目标岗位" not in text
    assert "\\# x ---" in lines
    assert "\\#学校" in lines and "\\- 教育" in lines
    assert "- x" in lines and "- y" in lines


# ---------------------------------------------------------------- HTTP

from test_resume_snapshot import _PROJECTS, _digest, _request, _uid, _user  # noqa: E402


def _saved(auth_client, uid, **overrides):
    made = _user(auth_client, uid, _PROJECTS)
    body = _request(made, [(0, [0, 1]), (2, [1])], scenario="campus_recruit", **overrides).model_dump(mode="json", exclude_none=True)
    resp = auth_client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    return uid, made, resp.json()


def _export(auth_client, uid, rid, fmt):
    return auth_client.get(f"/api/resumes/{uid}/{rid}/export", params={"format": fmt} if fmt else {})


def test_http_exports_both_formats(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert snap["markup"] is None
    for fmt in ("markup", "text"):
        resp = _export(auth_client, uid, snap["id"], fmt)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert set(body) == {"resume_id", "format", "content"}
        assert (body["resume_id"], body["format"]) == (snap["id"], fmt)
        expected = r.render(ResumeSnapshot(**snap), fmt)
        assert body["content"] == expected and expected
    markup = _export(auth_client, uid, snap["id"], "markup").json()["content"]
    assert markup.startswith("@[name](姓名: 张三)") and "# 产品实习生" in markup and "::internship_experience" in markup
    assert "清洗数据" in markup and "搭建看板" in markup and "写论文" in markup and "写周报" not in markup
    text = _export(auth_client, uid, snap["id"], "text").json()["content"]
    assert text.startswith("张三\n") and "::" not in text and "@[" not in text


def test_http_every_status_can_be_exported(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    base = f"/api/resumes/{uid}/{snap['id']}"
    assert _export(auth_client, uid, snap["id"], "markup").status_code == 200
    assert auth_client.post(f"{base}/submit").status_code == 200
    assert _export(auth_client, uid, snap["id"], "text").status_code == 200
    assert auth_client.post(f"{base}/archive").status_code == 200
    assert _export(auth_client, uid, snap["id"], "markup").status_code == 200


def test_http_errors(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert _export(auth_client, uid, snap["id"], None).status_code == 422
    assert _export(auth_client, uid, snap["id"], "pdf").status_code == 422
    gone = _export(auth_client, uid, "nope", "markup")
    assert gone.status_code == 404 and gone.json()["code"] == "RESUME_NOT_FOUND"
    bad = _export(auth_client, "bad.id", "x", "markup")
    assert bad.status_code == 403 and bad.json()["code"] == "ACCESS_DENIED"
    other = _export(auth_client, _uid(), snap["id"], "markup")
    assert other.status_code == 403 and other.json()["code"] == "ACCESS_DENIED"


def test_http_export_writes_nothing(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    before = _digest()
    for fmt in ("markup", "text"):
        _export(auth_client, uid, snap["id"], fmt)
    assert _digest() == before
    assert auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()["updated_at"] == snap["updated_at"]


def test_http_export_is_frozen_against_library_and_profile_changes(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    first = _export(auth_client, uid, snap["id"], "markup").json()["content"]
    assert auth_client.patch(f"/api/points/{uid}/{made[0]['points'][0]}", json={"line": "改过的原文"}).status_code == 200
    assert auth_client.post(f"/api/points/{uid}/{made[0]['points'][1]}/status", json={"action": "archive"}).status_code == 200
    assert auth_client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "李四"}}).status_code == 200
    assert _export(auth_client, uid, snap["id"], "markup").json()["content"] == first


def test_http_export_does_not_read_library_or_profile(auth_client, uid, monkeypatch):
    from app import database
    from app.modules.resume_snapshot import service as snapshot_service

    uid, made, snap = _saved(auth_client, uid)

    def boom(*args, **kwargs):
        raise AssertionError("export must only read the snapshot file")

    monkeypatch.setattr(database.Database, "load_point_library", staticmethod(boom))
    monkeypatch.setattr(database.Database, "get_profile", staticmethod(boom))
    monkeypatch.setattr(snapshot_service, "build_structure", boom)
    assert _export(auth_client, uid, snap["id"], "markup").status_code == 200


def test_http_existing_snapshot_routes_still_work(auth_client, uid):
    uid, made, snap = _saved(auth_client, uid)
    assert auth_client.get(f"/api/resumes/{uid}/{snap['id']}").json()["id"] == snap["id"]
    assert [x["id"] for x in auth_client.get(f"/api/resumes/{uid}").json()] == [snap["id"]]
    assert "/api/resumes/{user_id}/{resume_id}/export" in auth_client.get("/openapi.json").json()["paths"]
