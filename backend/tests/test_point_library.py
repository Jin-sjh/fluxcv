"""
Point library (change experience-point-library): models, storage and service rules.
"""

import asyncio
import json

import pytest

from app.exceptions import PointLibraryException, ProfileNotFoundException
from app.main import fluxcv_exception_handler


# ---------------------------------------------------------------- 1.1 status code

def _handle(exc):
    response = asyncio.run(fluxcv_exception_handler(None, exc))
    return response.status_code, json.loads(response.body)


def test_status_code_point_library_exception_uses_its_status():
    status, body = _handle(
        PointLibraryException("busy", code="VERSION_CONFLICT", status_code=409, details={"x": 1})
    )
    assert status == 409
    assert body == {"status": "error", "code": "VERSION_CONFLICT", "message": "busy", "details": {"x": 1}}


def test_status_code_existing_exceptions_still_400():
    status, body = _handle(ProfileNotFoundException("u1"))
    assert status == 400
    assert body["code"] == "PROFILE_NOT_FOUND"


# ---------------------------------------------------------------- 1.2 models

from pydantic import ValidationError  # noqa: E402

from app.models import (  # noqa: E402
    PointCreate,
    PointUpdate,
    ProjectCreate,
    StatusChange,
)


def test_model_line_must_not_be_blank():
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="   ")
    assert PointCreate(project_id="p1", line="  清洗数据  ").line == "清洗数据"
    with pytest.raises(ValidationError):
        PointUpdate(line="\n")


def test_model_tags_deduplicated_in_order():
    point = PointCreate(project_id="p1", line="x", tags=["SQL", "数据分析", "SQL", " 数据分析 ", ""])
    assert point.tags == ["SQL", "数据分析"]
    assert PointUpdate(tags=["a", "a"]).tags == ["a"]


def test_model_enumerations_are_closed():
    with pytest.raises(ValidationError):
        ProjectCreate(name="p", type="job")
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="x", status="archived")
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="x", actor="robot")
    with pytest.raises(ValidationError):
        StatusChange(action="delete")
    assert PointCreate(project_id="p1", line="x").actor == "human"


def test_model_project_name_required():
    with pytest.raises(ValidationError):
        ProjectCreate(name=" ")
    assert ProjectCreate(name="平台").type == "project"


# ---------------------------------------------------------------- 1.3 storage

from app import database  # noqa: E402
from app.database import Database, validate_user_id  # noqa: E402


@pytest.mark.parametrize("bad", ["bad.id", r"..\x", "../x", "a/b", "", "x" * 65, "中文"])
def test_storage_rejects_invalid_user_id(bad):
    with pytest.raises(PointLibraryException) as info:
        validate_user_id(bad)
    assert info.value.status_code == 400
    assert info.value.code == "INVALID_USER_ID"
    with pytest.raises(PointLibraryException):
        Database.load_point_library(bad)


def test_storage_roundtrip_and_location():
    from db_helpers import point_library_row

    uid = "u_storage_rt"
    assert Database.load_point_library(uid) is None
    data = {"schema_version": 1, "user_id": uid, "projects": {}, "points": {"p": {"line": "清洗数据"}}}
    Database.save_point_library(uid, data)
    assert point_library_row(uid)["data"] == data
    assert not (database.DATA_DIR / "point_library").exists()
    assert Database.load_point_library(uid) == data


def test_storage_delete():
    uid = "u_storage_del"
    Database.save_point_library(uid, {"schema_version": 1})
    assert Database.delete_point_library(uid) is True
    assert Database.load_point_library(uid) is None
    assert Database.delete_point_library(uid) is False


def test_storage_failed_write_keeps_previous_file(monkeypatch):
    from db_helpers import point_library_row

    uid = "u_storage_crash"
    Database.save_point_library(uid, {"schema_version": 1, "points": {"a": 1}})

    def crash(*args, **kwargs):
        raise OSError("database down")

    monkeypatch.setattr(database, "get_connection", crash)
    with pytest.raises(OSError):
        Database.save_point_library(uid, {"schema_version": 1, "points": {"b": 2}})
    monkeypatch.undo()
    assert point_library_row(uid)["data"] == {"schema_version": 1, "points": {"a": 1}}
    assert Database.load_point_library(uid) == {"schema_version": 1, "points": {"a": 1}}
    assert not (database.DATA_DIR / "point_library").exists()


def test_storage_folder_is_not_loaded_as_user_files():
    from db_helpers import profile_documents

    Database.save_point_library("user_storage_ghost", {"user_id": "user_storage_ghost", "user_profile": {}})
    assert profile_documents() == {}
    assert not (database.DATA_DIR / "point_library").exists()


# ---------------------------------------------------------------- 1.4 service: CRUD and human-first rules

import uuid  # noqa: E402

from app.models import ProjectUpdate  # noqa: E402
from app.modules.point_library import PointLibraryService  # noqa: E402


@pytest.fixture
def svc():
    return PointLibraryService()


@pytest.fixture
def uid():
    return f"u_{uuid.uuid4().hex[:12]}"


def _project(svc, uid, name="校园二手平台"):
    return svc.create_project(uid, ProjectCreate(name=name, organization="某大学", type="campus"))


def _point(svc, uid, project_id, line="搭建交易撮合流程", **kw):
    return svc.create_point(uid, PointCreate(project_id=project_id, line=line, **kw))


def _error(fn, *args):
    with pytest.raises(PointLibraryException) as info:
        fn(*args)
    return info.value


def test_service_unknown_user_is_empty(svc, uid):
    assert svc.list_projects(uid) == []
    assert svc.list_points(uid) == []


def test_service_project_crud(svc, uid):
    project = _project(svc, uid)
    assert [p.id for p in svc.list_projects(uid)] == [project.id]
    updated = svc.update_project(uid, project.id, ProjectUpdate(role="负责人"))
    assert updated.role == "负责人" and updated.name == "校园二手平台"
    svc.delete_project(uid, project.id)
    assert svc.list_projects(uid) == []
    assert _error(svc.delete_project, uid, project.id).code == "PROJECT_NOT_FOUND"
    assert _error(svc.update_project, uid, "nope", ProjectUpdate(name="x")).status_code == 404


def test_service_project_with_points_cannot_be_deleted(svc, uid):
    project = _project(svc, uid)
    _point(svc, uid, project.id)
    err = _error(svc.delete_project, uid, project.id)
    assert (err.status_code, err.code) == (409, "PROJECT_NOT_EMPTY")
    assert len(svc.list_projects(uid)) == 1


def test_service_human_create_defaults(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, tags=["统筹"], metric="DAU 800+")
    assert (point.status, point.source, point.version, point.updated_by) == ("confirmed", "human", 1, "human")
    assert point.tags == ["统筹"] and point.metric == "DAU 800+"
    assert _point(svc, uid, project.id, line="b", status="draft").status == "draft"
    assert svc.get_point(uid, point.id) == point


def test_service_ai_create_is_suggested(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, status="confirmed", actor="ai")
    assert (point.status, point.source, point.updated_by) == ("suggested", "ai", "ai")


def test_service_create_requires_project(svc, uid):
    err = _error(_point, svc, uid, "missing")
    assert (err.status_code, err.code) == (404, "PROJECT_NOT_FOUND")
    assert svc.list_points(uid) == []


def test_service_list_filters(svc, uid):
    a, b = _project(svc, uid, "A"), _project(svc, uid, "B")
    p1 = _point(svc, uid, a.id, line="一", tags=["数据分析"])
    p2 = _point(svc, uid, b.id, line="二", status="draft")
    assert {p.id for p in svc.list_points(uid)} == {p1.id, p2.id}
    assert [p.id for p in svc.list_points(uid, project_id=a.id)] == [p1.id]
    assert [p.id for p in svc.list_points(uid, status="draft")] == [p2.id]
    assert [p.id for p in svc.list_points(uid, tag="数据分析")] == [p1.id]


def test_service_missing_point(svc, uid):
    for fn, args in [
        (svc.get_point, (uid, "nope")),
        (svc.update_point, (uid, "nope", PointUpdate(line="x"))),
        (svc.delete_point, (uid, "nope", "human")),
    ]:
        err = _error(fn, *args)
        assert (err.status_code, err.code) == (404, "POINT_NOT_FOUND")


def test_service_human_edits_ai_point(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor="ai")
    updated = svc.update_point(uid, point.id, PointUpdate(line="负责门店排班与补货协调"))
    assert updated.line == "负责门店排班与补货协调"
    assert (updated.source, updated.version, updated.updated_by) == ("ai_edited_by_human", 2, "human")


def test_service_human_edit_keeps_human_source_and_clears_metric(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, metric="DAU 800+")
    updated = svc.update_point(uid, point.id, PointUpdate(metric=None, tags=["Python"]))
    assert updated.source == "human" and updated.metric is None and updated.tags == ["Python"]
    assert updated.line == point.line


def test_service_update_to_missing_project(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id)
    err = _error(svc.update_point, uid, point.id, PointUpdate(project_id="missing"))
    assert err.code == "PROJECT_NOT_FOUND"


@pytest.mark.parametrize("source_actor, status, reason", [
    ("human", None, "human_source"),
    ("ai", "locked", "locked"),
])
def test_service_ai_cannot_overwrite_protected(svc, uid, source_actor, status, reason):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor=source_actor)
    if status == "locked":
        point = svc.change_status(uid, point.id, StatusChange(action="lock"))
    err = _error(svc.update_point, uid, point.id, PointUpdate(line="AI 改写", actor="ai"))
    assert (err.status_code, err.code, err.details["reason"]) == (409, "POINT_PROTECTED", reason)
    after = svc.get_point(uid, point.id)
    assert after.line == point.line and after.version == point.version


def test_service_ai_edits_own_suggestion(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor="ai")
    updated = svc.update_point(uid, point.id, PointUpdate(line="润色后", actor="ai"))
    assert (updated.line, updated.source, updated.version, updated.updated_by) == ("润色后", "ai", 2, "ai")


def test_service_delete_only_by_human(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor="ai")
    err = _error(svc.delete_point, uid, point.id, "ai")
    assert (err.status_code, err.code, err.details["reason"]) == (409, "POINT_PROTECTED", "ai_not_allowed")
    assert svc.get_point(uid, point.id).id == point.id
    svc.delete_point(uid, point.id, "human")
    assert _error(svc.get_point, uid, point.id).code == "POINT_NOT_FOUND"
    assert point.id not in svc._load(uid)["history"]


# ---------------------------------------------------------------- 1.5 service: status, versions, rollback

from app.models import RollbackRequest  # noqa: E402


def _status(svc, uid, point_id, action, actor="human", expected_version=None):
    request = StatusChange(action=action, actor=actor, expected_version=expected_version)
    return svc.change_status(uid, point_id, request)


@pytest.mark.parametrize("start, action, end", [
    ("draft", "confirm", "confirmed"),
    ("suggested", "confirm", "confirmed"),
    ("draft", "lock", "locked"),
    ("suggested", "lock", "locked"),
    ("confirmed", "lock", "locked"),
    ("locked", "unlock", "confirmed"),
    ("draft", "archive", "archived"),
    ("suggested", "archive", "archived"),
    ("confirmed", "archive", "archived"),
    ("locked", "archive", "archived"),
])
def test_service_status_transitions(svc, uid, start, action, end):
    project = _project(svc, uid)
    if start == "suggested":
        point = _point(svc, uid, project.id, actor="ai")
    else:
        point = _point(svc, uid, project.id, status=start)
    assert point.status == start
    changed = _status(svc, uid, point.id, action)
    assert changed.status == end and changed.version == point.version + 1
    if end == "archived":
        assert changed.archived_from == start
        restored = _status(svc, uid, point.id, "restore")
        assert restored.status == start and restored.archived_from is None
        assert restored.line == point.line


@pytest.mark.parametrize("start, action", [
    ("confirmed", "confirm"),
    ("locked", "confirm"),
    ("locked", "lock"),
    ("confirmed", "unlock"),
    ("draft", "restore"),
])
def test_service_invalid_transitions(svc, uid, start, action):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, status=start)
    err = _error(_status, svc, uid, point.id, action)
    assert (err.status_code, err.code) == (409, "INVALID_STATUS_TRANSITION")
    assert svc.get_point(uid, point.id).status == start


def test_service_archived_point_transitions_and_edits(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id)
    _status(svc, uid, point.id, "archive")
    for action in ("confirm", "lock", "unlock", "archive"):
        assert _error(_status, svc, uid, point.id, action).code == "INVALID_STATUS_TRANSITION"
    err = _error(svc.update_point, uid, point.id, PointUpdate(line="x"))
    assert (err.code, err.details["reason"]) == ("POINT_PROTECTED", "archived")
    assert _error(svc.rollback, uid, point.id, RollbackRequest(version=1)).code == "POINT_PROTECTED"


def test_service_archived_hidden_by_default(svc, uid):
    project = _project(svc, uid)
    keep = [_point(svc, uid, project.id, line=f"点{i}") for i in range(2)]
    gone = _point(svc, uid, project.id, line="归档")
    _status(svc, uid, gone.id, "archive")
    assert {p.id for p in svc.list_points(uid)} == {p.id for p in keep}
    assert [p.id for p in svc.list_points(uid, status="archived")] == [gone.id]


def test_service_ai_cannot_change_status(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor="ai")
    for action in ("confirm", "lock", "archive"):
        err = _error(_status, svc, uid, point.id, action, "ai")
        assert (err.code, err.details["reason"]) == ("POINT_PROTECTED", "ai_not_allowed")
    assert svc.get_point(uid, point.id).status == "suggested"


def test_service_every_write_adds_history(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, line="v1")
    svc.update_point(uid, point.id, PointUpdate(line="v2"))
    svc.update_point(uid, point.id, PointUpdate(line="v3"))
    history = svc.get_history(uid, point.id)
    assert [h.version for h in history] == [1, 2, 3]
    assert [h.snapshot.line for h in history] == ["v1", "v2", "v3"]
    assert [h.action for h in history] == ["create", "update", "update"]
    assert all(h.actor == "human" and h.at for h in history)
    assert _error(svc.get_history, uid, "nope").code == "POINT_NOT_FOUND"


def test_service_version_conflict(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id)
    svc.update_point(uid, point.id, PointUpdate(line="v2"))
    svc.update_point(uid, point.id, PointUpdate(line="v3", expected_version=2))
    calls = (
        lambda: svc.update_point(uid, point.id, PointUpdate(line="x", expected_version=2)),
        lambda: _status(svc, uid, point.id, "lock", expected_version=2),
        lambda: svc.rollback(uid, point.id, RollbackRequest(version=1, expected_version=2)),
    )
    for call in calls:
        err = _error(call)
        assert (err.status_code, err.code, err.details["current_version"]) == (409, "VERSION_CONFLICT", 3)
    assert svc.get_point(uid, point.id).version == 3


def test_service_rollback_restores_content(svc, uid):
    a, b = _project(svc, uid, "A"), _project(svc, uid, "B")
    point = _point(svc, uid, a.id, line="v1", tags=["Python"], metric="m1")
    svc.update_point(uid, point.id, PointUpdate(line="v2", tags=["t2"], metric=None, project_id=b.id))
    _status(svc, uid, point.id, "lock")
    rolled = svc.rollback(uid, point.id, RollbackRequest(version=1))
    assert (rolled.line, rolled.tags, rolled.metric, rolled.project_id) == ("v1", ["Python"], "m1", a.id)
    assert rolled.status == "locked" and rolled.version == 4
    history = svc.get_history(uid, point.id)
    assert [h.version for h in history] == [1, 2, 3, 4] and history[-1].action == "rollback"
    err = _error(svc.rollback, uid, point.id, RollbackRequest(version=9))
    assert (err.status_code, err.code) == (404, "VERSION_NOT_FOUND")


def test_service_rollback_keeps_human_protection(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, line="AI 写的", actor="ai")
    svc.update_point(uid, point.id, PointUpdate(line="人工改的"))
    rolled = svc.rollback(uid, point.id, RollbackRequest(version=1))
    assert rolled.line == "AI 写的" and rolled.source == "ai_edited_by_human"
    err = _error(svc.update_point, uid, point.id, PointUpdate(line="AI 再改", actor="ai"))
    assert err.code == "POINT_PROTECTED"


def test_service_ai_cannot_rollback(svc, uid):
    project = _project(svc, uid)
    point = _point(svc, uid, project.id, actor="ai")
    svc.update_point(uid, point.id, PointUpdate(line="v2", actor="ai"))
    err = _error(svc.rollback, uid, point.id, RollbackRequest(version=1, actor="ai"))
    assert (err.code, err.details["reason"]) == ("POINT_PROTECTED", "ai_not_allowed")


def test_service_rollback_to_deleted_project(svc, uid):
    a, b = _project(svc, uid, "A"), _project(svc, uid, "B")
    point = _point(svc, uid, a.id)
    svc.update_point(uid, point.id, PointUpdate(project_id=b.id))
    svc.delete_project(uid, a.id)
    assert _error(svc.rollback, uid, point.id, RollbackRequest(version=1)).code == "PROJECT_NOT_FOUND"


def test_service_survives_reload(uid):
    first = PointLibraryService()
    project = _project(first, uid)
    point = _point(first, uid, project.id)
    first.update_point(uid, point.id, PointUpdate(line="v2"))
    second = PointLibraryService()
    assert second.list_projects(uid) == first.list_projects(uid)
    assert second.get_point(uid, point.id) == first.get_point(uid, point.id)
    assert second.get_history(uid, point.id) == first.get_history(uid, point.id)


# ---------------------------------------------------------------- change resume-structure 2.4: read-only snapshot

from app import database  # noqa: E402
from app.models import StatusChange  # noqa: E402


def test_snapshot_returns_all_projects_and_points(svc, uid):
    first = _project(svc, uid, "项目一")
    second = _project(svc, uid, "项目二")
    lines = {}
    for status in ("draft", "confirmed", "locked"):
        lines[status] = _point(svc, uid, first.id, line=f"{status} 点", status=status).id
    lines["suggested"] = _point(svc, uid, first.id, line="AI 建议", actor="ai").id
    archived = _point(svc, uid, second.id, line="将被归档")
    svc.change_status(uid, archived.id, StatusChange(action="archive"))

    projects, points = svc.snapshot(uid)
    stored = Database.load_point_library(uid)
    # JSONB canonicalises object keys, so read order is the stored document order.
    assert {p.name for p in projects} == {"项目一", "项目二"}
    assert [p.name for p in projects] == [
        stored["projects"][pid]["name"] for pid in stored["projects"]
    ]
    assert {p.line for p in points} == {
        "draft 点", "confirmed 点", "locked 点", "AI 建议", "将被归档"
    }
    assert [p.line for p in points] == [
        stored["points"][pid]["line"] for pid in stored["points"]
    ]
    assert sorted(p.status for p in points) == sorted(
        ["draft", "confirmed", "locked", "suggested", "archived"]
    )


def test_snapshot_does_not_write(svc, uid):
    from db_helpers import point_library_row

    project = _project(svc, uid)
    _point(svc, uid, project.id)
    before = point_library_row(uid)["data"]
    svc.snapshot(uid)
    assert point_library_row(uid)["data"] == before


def test_snapshot_unknown_user_creates_nothing(svc, uid):
    from db_helpers import business_digest, point_library_row

    before = business_digest()
    assert svc.snapshot(uid) == ([], [])
    assert point_library_row(uid) is None
    assert business_digest() == before
