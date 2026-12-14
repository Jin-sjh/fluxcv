"""
Resume snapshot (save, freeze, status, sync, copy, delete), change resume-snapshot.

No test here reaches an LLM: the snapshot code never calls one. All data goes into the
temporary DATA_DIR set up by conftest.py, never backend/data.
"""

import pytest
from pydantic import ValidationError

from app.exceptions import ResumeSnapshotException
from app.models.resume_snapshot import (
    ID_MAX_CHARS,
    ResumeCreateRequest,
    ResumeSnapshot,
    ResumeSummary,
    ResumeSyncResult,
    ResumeUpdateRequest,
    SubmitRequest,
    UnsyncedPoint,
    truncate_id,
)

# ---------------------------------------------------------------- 1.1 models and exception


def _create(**overrides):
    body = {"jd": {"company": "字节", "position": "产品实习生", "text": "招聘产品实习生"},
            "selection": [{"project_id": "p-1", "point_ids": ["pt-1"]}]}
    body.update(overrides)
    return body


def test_model_create_accepts_valid_requests():
    request = ResumeCreateRequest(**_create())
    assert request.title is None and request.scenario is None
    assert request.jd.text == "招聘产品实习生"
    assert ResumeCreateRequest(**_create(scenario="campus_recruit", title="  我的简历  ")).title == "我的简历"
    assert ResumeCreateRequest(**_create(scenario=None)).scenario is None


def test_model_create_strips_and_defaults_jd_fields():
    request = ResumeCreateRequest(**_create(jd={"text": "  JD 原文  "}))
    assert (request.jd.company, request.jd.position, request.jd.text) == ("", "", "JD 原文")


@pytest.mark.parametrize("body", [
    _create(jd={"text": "   "}),
    _create(jd={"text": "x" * 10001}),
    _create(jd={"company": "c" * 101, "text": "ok"}),
    _create(jd={"position": "p" * 101, "text": "ok"}),
    _create(title="t" * 101),
    _create(selection=[]),
    _create(selection=[{"project_id": f"p-{i}", "point_ids": ["a"]} for i in range(51)]),
    _create(selection=[{"project_id": "p-1", "point_ids": []}]),
    _create(selection=[{"project_id": "p-1", "point_ids": [f"pt-{i}" for i in range(201)]}]),
    _create(selection=[{"project_id": "x" * 65, "point_ids": ["a"]}]),
    _create(selection=[{"project_id": "p-1", "point_ids": ["x" * 65]}]),
    _create(scenario="gov"),
    _create(unexpected=1),
    _create(jd={"text": "ok", "extra": 1}),
    _create(selection=[{"project_id": "p-1", "point_ids": ["a"], "extra": 1}]),
    {},
])
def test_model_create_rejects_invalid(body):
    with pytest.raises(ValidationError):
        ResumeCreateRequest(**body)


def test_model_create_limits_are_inclusive():
    ResumeCreateRequest(**_create(
        title="t" * 100, jd={"company": "c" * 100, "position": "p" * 100, "text": "x" * 10000},
        selection=[{"project_id": "x" * 64, "point_ids": ["y" * 64] * 1}]))
    ResumeCreateRequest(**_create(
        selection=[{"project_id": f"p-{i}", "point_ids": [f"pt-{j}" for j in range(200)]} for i in range(50)]))


def test_model_update_fields_are_optional_and_title_cannot_be_blank():
    assert ResumeUpdateRequest().title is None and ResumeUpdateRequest().jd is None
    assert ResumeUpdateRequest(jd={"company": "美团"}).jd.company == "美团"
    assert ResumeUpdateRequest(jd={"company": "美团"}).jd.position is None
    assert ResumeUpdateRequest(title=" 新标题 ").title == "新标题"
    for bad in ({"title": "   "}, {"title": "t" * 101}, {"jd": {"text": "  "}}, {"jd": {"text": "x" * 10001}},
                {"jd": {"company": "c" * 101}}, {"unexpected": 1}, {"jd": {"extra": 1}}):
        with pytest.raises(ValidationError):
            ResumeUpdateRequest(**bad)


def test_model_submit_has_defaults_and_limits():
    request = SubmitRequest()
    assert (request.company, request.position, request.applied_at, request.channel) == (None, None, None, "")
    assert SubmitRequest(company=" 字节 ", position="产品", channel="官网").company == "字节"
    assert SubmitRequest(applied_at="2026-12-14T10:00:00Z").applied_at.year == 2026
    for bad in ({"channel": "c" * 101}, {"company": "c" * 101}, {"position": "p" * 101}, {"unexpected": 1}):
        with pytest.raises(ValidationError):
            SubmitRequest(**bad)


def _snapshot(**overrides):
    body = {
        "id": "r-1", "title": "字节 · 产品实习生", "status": "draft", "scenario": "campus_recruit",
        "jd": {"company": "字节", "position": "产品实习生", "text": "JD"},
        "modules": [
            {"key": "basic_info", "title": "基本信息", "content": {"name": "张三", "phone": "", "email": ""}},
            {"key": "internship_experience", "title": "实习经历",
             "content": [{"project": {"id": "p-1", "name": "某公司", "type": "internship"},
                          "points": [{"id": "pt-1", "line": "做了一件事", "version": 3}]}]},
        ],
        "applied_to": None,
        "created_at": "2026-12-14T10:00:00Z", "updated_at": "2026-12-14T10:00:00Z",
    }
    body.update(overrides)
    return body


def test_model_snapshot_shape():
    snap = ResumeSnapshot(**_snapshot())
    dumped = snap.model_dump(mode="json")
    assert set(dumped) == {"id", "title", "status", "scenario", "jd", "modules", "applied_to", "created_at", "updated_at"}
    assert dumped["applied_to"] is None and dumped["modules"][1]["content"][0]["points"][0]["version"] == 3
    applied = {"company": "字节", "position": "产品实习生", "applied_at": "2026-12-15T09:00:00Z", "channel": ""}
    assert ResumeSnapshot(**_snapshot(status="submitted", applied_to=applied)).applied_to.company == "字节"


def test_model_snapshot_rejects_unknown_status_and_scenario():
    for bad in ({"status": "done"}, {"scenario": "gov"}):
        with pytest.raises(ValidationError):
            ResumeSnapshot(**_snapshot(**bad))


def test_model_summary_has_no_modules():
    summary = ResumeSummary(
        id="r-1", title="t", status="submitted", scenario="internship",
        jd={"company": "字节", "position": "产品"}, applied_to=None,
        created_at="2026-12-14T10:00:00Z", updated_at="2026-12-14T10:00:00Z")
    dumped = summary.model_dump(mode="json")
    assert "modules" not in dumped and dumped["jd"] == {"company": "字节", "position": "产品"}


def test_model_sync_result_shape():
    result = ResumeSyncResult(
        resume=_snapshot(),
        unsynced_points=[UnsyncedPoint(point_id="pt-1", project_id="p-1", line="原文", reason="moved")],
        dropped_modules=["skills"])
    dumped = result.model_dump(mode="json")
    assert set(dumped) == {"resume", "unsynced_points", "dropped_modules"}
    assert dumped["unsynced_points"][0]["reason"] == "moved"
    with pytest.raises(ValidationError):
        UnsyncedPoint(point_id="a", project_id="b", line="c", reason="gone")


def test_truncate_id_limits_length_and_keeps_short_ids():
    assert truncate_id("abc") == "abc"
    assert len(truncate_id("x" * 500)) == ID_MAX_CHARS
    assert truncate_id(None) == "None" and truncate_id(123) == "123"


def test_exception_carries_status_code_and_details():
    exc = ResumeSnapshotException("nope", code="RESUME_NOT_FOUND", status_code=404, details={"resume_id": "r-1"})
    assert (exc.status_code, exc.code, exc.details) == (404, "RESUME_NOT_FOUND", {"resume_id": "r-1"})
    assert ResumeSnapshotException("x", code="X").status_code == 400
    assert exc.to_dict()["code"] == "RESUME_NOT_FOUND"


def test_exception_is_turned_into_http_response(client):
    from app.main import app

    @app.get("/__probe_snapshot_exception")
    async def _probe():
        raise ResumeSnapshotException("conflict", code="RESUME_STATUS_CONFLICT", status_code=409,
                                      details={"status": "submitted"})

    try:
        response = client.get("/__probe_snapshot_exception")
        assert response.status_code == 409
        body = response.json()
        assert body["code"] == "RESUME_STATUS_CONFLICT" and body["details"] == {"status": "submitted"}
    finally:
        app.router.routes.pop()


# ---------------------------------------------------------------- 1.2 storage

from app import database  # noqa: E402
from app.database import Database  # noqa: E402
from app.exceptions import PointLibraryException  # noqa: E402


def _resume_file(uid):
    return database.DATA_DIR / "resumes" / f"{uid}.json"


def test_storage_roundtrip_and_location():
    uid = "u_rs_storage_rt"
    assert Database.load_resumes(uid) is None
    data = {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {"title": "简历"}}}
    Database.save_resumes(uid, data)
    assert _resume_file(uid).exists()
    assert not list(_resume_file(uid).parent.glob("*.tmp"))
    assert Database.load_resumes(uid) == data


def test_storage_delete():
    uid = "u_rs_storage_del"
    Database.save_resumes(uid, {"schema_version": 1, "resumes": {}})
    assert Database.delete_resumes(uid) is True
    assert Database.load_resumes(uid) is None and not _resume_file(uid).exists()
    assert Database.delete_resumes(uid) is False


@pytest.mark.parametrize("bad", ["", "a/b", "..", "a b", "x" * 65, "用户", "a.b"])
def test_storage_invalid_user_id_is_400_and_creates_nothing(bad):
    before = sorted(p.name for p in (database.DATA_DIR / "resumes").glob("*")) if (database.DATA_DIR / "resumes").exists() else []
    for call in (lambda: Database.load_resumes(bad), lambda: Database.save_resumes(bad, {}),
                 lambda: Database.delete_resumes(bad)):
        with pytest.raises(PointLibraryException) as info:
            call()
        assert (info.value.status_code, info.value.code) == (400, "INVALID_USER_ID")
    after = sorted(p.name for p in (database.DATA_DIR / "resumes").glob("*")) if (database.DATA_DIR / "resumes").exists() else []
    assert after == before


def test_storage_failed_write_keeps_previous_file(monkeypatch):
    uid = "u_rs_storage_crash"
    Database.save_resumes(uid, {"schema_version": 1, "resumes": {"a": 1}})
    path = _resume_file(uid)
    before = path.read_bytes()

    def crash(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(database.os, "replace", crash)
    with pytest.raises(OSError):
        Database.save_resumes(uid, {"schema_version": 1, "resumes": {"b": 2}})
    monkeypatch.undo()
    assert path.read_bytes() == before
    assert not list(path.parent.glob("*.tmp"))
    assert Database.load_resumes(uid) == {"schema_version": 1, "resumes": {"a": 1}}


def test_storage_users_do_not_affect_each_other():
    Database.save_resumes("u_rs_a", {"resumes": {"a": 1}})
    Database.save_resumes("u_rs_b", {"resumes": {"b": 2}})
    Database.delete_resumes("u_rs_a")
    assert Database.load_resumes("u_rs_b") == {"resumes": {"b": 2}}


def test_storage_does_not_touch_user_or_point_library_files():
    uid = "u_rs_storage_iso"
    Database.save_point_library(uid, {"schema_version": 1, "points": {}})
    user_file = database.DATA_DIR / f"user_{uid}.json"
    before = (database.DATA_DIR / "point_library" / f"{uid}.json").read_bytes()
    Database.save_resumes(uid, {"resumes": {}})
    Database.delete_resumes(uid)
    assert (database.DATA_DIR / "point_library" / f"{uid}.json").read_bytes() == before
    assert not user_file.exists()


def test_storage_folder_is_not_loaded_as_user_files():
    Database.save_resumes("user_rs_ghost", {"user_id": "user_rs_ghost", "resumes": {}})
    database._load_all_data()
    assert "user_rs_ghost" not in database._memory_storage["profiles"]
