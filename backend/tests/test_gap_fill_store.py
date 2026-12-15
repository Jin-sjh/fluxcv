"""
Gap fill, task 2.1: PointLibraryService.add_suggested_points.
Uses the library service directly; every test has its own user id (shared temp DATA_DIR).
"""

import json
import uuid

import pytest

from app.database import _point_library_path
from app.exceptions import PointLibraryException
from app.models import PointCreate, ProjectCreate, StatusChange
from app.modules.point_library.service import PointLibraryService, line_key

service = PointLibraryService()


def _uid():
    return "store" + uuid.uuid4().hex[:10]


def _library(uid):
    """A library with two projects: p1 has a confirmed, a suggested and an archived point."""
    p1 = service.create_project(uid, ProjectCreate(name="数据平台", organization="某公司", type="work"))
    p2 = service.create_project(uid, ProjectCreate(name="学生会", type="campus"))
    confirmed = service.create_point(uid, PointCreate(project_id=p1.id, line="搭建日报看板", tags=["数据分析"]))
    suggested = service.create_point(uid, PointCreate(project_id=p1.id, line="整理需求文档", actor="ai"))
    archived = service.create_point(uid, PointCreate(project_id=p1.id, line="负责活动执行"))
    service.change_status(uid, archived.id, StatusChange(action="archive"))
    return p1, p2, confirmed, suggested, archived


def _ai(project_id, line, tags=None):
    return PointCreate(project_id=project_id, line=line, tags=tags or [], actor="ai")


def _raw(uid):
    return _point_library_path(uid).read_bytes()


def _json(uid):
    return json.loads(_raw(uid))


def test_line_key_folds_whitespace_and_case():
    assert line_key("  Led   the\tTEAM ") == "led the team"
    assert line_key("带领 团队") == line_key("带领  团队")


def test_adds_suggested_ai_points_with_history():
    uid = _uid()
    p1, *_ = _library(uid)
    created, skipped = service.add_suggested_points(uid, [_ai(p1.id, "带领 3 人团队上线看板", ["数据分析"]), _ai(p1.id, "推动流程优化")])
    assert skipped == [] and len(created) == 2
    for point in created:
        assert (point.status, point.source, point.version, point.updated_by) == ("suggested", "ai", 1, "ai")
        assert point.project_id == p1.id and point.metric is None
    assert created[0].tags == ["数据分析"]
    data = _json(uid)
    for point in created:
        assert data["points"][point.id]["status"] == "suggested"
        history = data["history"][point.id]
        assert len(history) == 1 and history[0]["action"] == "create" and history[0]["actor"] == "ai"


def test_existing_points_and_history_are_equal_as_json_afterwards():
    uid = _uid()
    p1, *_ = _library(uid)
    before = _json(uid)
    created, _ = service.add_suggested_points(uid, [_ai(p1.id, "新的一条"), _ai(p1.id, "又一条")])
    after = _json(uid)
    new_ids = {p.id for p in created}
    assert {k: v for k, v in after["points"].items() if k not in new_ids} == before["points"]
    assert {k: v for k, v in after["history"].items() if k not in new_ids} == before["history"]
    assert after["projects"] == before["projects"]
    assert set(after["points"]) - set(before["points"]) == new_ids


def test_duplicates_of_existing_points_of_any_status_are_skipped():
    uid = _uid()
    p1, *_ = _library(uid)
    created, skipped = service.add_suggested_points(uid, [
        _ai(p1.id, "  搭建日报看板 "),         # confirmed
        _ai(p1.id, "整理需求文档"),            # suggested
        _ai(p1.id, "负责活动执行"),            # archived
        _ai(p1.id, "一条新的"),
    ])
    assert [p.line for p in created] == ["一条新的"]
    assert skipped == ["搭建日报看板", "整理需求文档", "负责活动执行"]


def test_same_line_in_another_project_is_not_a_duplicate():
    uid = _uid()
    p1, p2, *_ = _library(uid)
    created, skipped = service.add_suggested_points(uid, [_ai(p2.id, "搭建日报看板")])
    assert len(created) == 1 and skipped == []


def test_duplicates_inside_the_batch_keep_only_the_first():
    uid = _uid()
    p1, *_ = _library(uid)
    created, skipped = service.add_suggested_points(uid, [_ai(p1.id, "Led the Team"), _ai(p1.id, "led  the team")])
    assert [p.line for p in created] == ["Led the Team"] and skipped == ["led  the team"]


def test_nothing_to_write_does_not_touch_the_file(monkeypatch):
    uid = _uid()
    p1, *_ = _library(uid)
    before = _raw(uid)
    saves = []
    monkeypatch.setattr(PointLibraryService, "_save", lambda self, u, d: saves.append(u))
    assert service.add_suggested_points(uid, []) == ([], [])
    created, skipped = service.add_suggested_points(uid, [_ai(p1.id, "搭建日报看板")])
    assert created == [] and skipped == ["搭建日报看板"]
    assert saves == [] and _raw(uid) == before


def test_a_single_save_for_the_whole_batch(monkeypatch):
    uid = _uid()
    p1, *_ = _library(uid)
    saves = []
    real = PointLibraryService._save
    monkeypatch.setattr(PointLibraryService, "_save", lambda self, u, d: (saves.append(u), real(self, u, d)))
    service.add_suggested_points(uid, [_ai(p1.id, "a1"), _ai(p1.id, "a2"), _ai(p1.id, "a3")])
    assert saves == [uid]


def test_unknown_project_is_404_and_leaves_the_file_alone():
    uid = _uid()
    p1, *_ = _library(uid)
    before = _raw(uid)
    with pytest.raises(PointLibraryException) as exc_info:
        service.add_suggested_points(uid, [_ai(p1.id, "好的一条"), _ai("no-such-project", "另一条")])
    assert exc_info.value.status_code == 404 and exc_info.value.code == "PROJECT_NOT_FOUND"
    assert _raw(uid) == before


def test_a_failure_before_saving_leaves_the_file_alone(monkeypatch):
    uid = _uid()
    p1, *_ = _library(uid)
    before = _raw(uid)
    real = PointLibraryService._add_point
    calls = []

    def flaky(self, data, request, action="create"):
        calls.append(request.line)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(self, data, request, action)

    monkeypatch.setattr(PointLibraryService, "_add_point", flaky)
    with pytest.raises(RuntimeError):
        service.add_suggested_points(uid, [_ai(p1.id, "x1"), _ai(p1.id, "x2"), _ai(p1.id, "x3")])
    assert _raw(uid) == before


def test_only_ai_requests_are_accepted():
    uid = _uid()
    p1, *_ = _library(uid)
    before = _raw(uid)
    with pytest.raises(ValueError):
        service.add_suggested_points(uid, [PointCreate(project_id=p1.id, line="人写的", actor="human")])
    assert _raw(uid) == before


def test_invalid_user_id_is_400():
    with pytest.raises(Exception) as exc_info:
        service.add_suggested_points("../evil", [_ai("p", "x")])
    assert getattr(exc_info.value, "status_code", None) == 400
