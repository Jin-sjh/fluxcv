"""
Resume import: commit suggested-update write tests (task 2.5)

confirm=false does not write; confirm=true uses update_point with expected_version;
conflict/ineligible go to failed_items.
"""

import pytest

from app.models.point import PointCreate, ProjectCreate
from app.modules.point_library.service import PointLibraryService
from db_helpers import point_library_row

URL_TEMPLATE = "/api/import/{uid}/commit"


def _snapshot(auth_client, uid):
    resp = auth_client.post(
        f"/api/import/{uid}/source",
        json={"text": "简历原文", "scenario": "internship", "title": "我的简历"},
    )
    assert resp.status_code == 200
    return resp.json()["id"]


def _ai_point(svc, uid, line="原描述", status="draft", tags=None, metric=None, source="ai"):
    proj = svc.create_project(uid, ProjectCreate(name="项目A"))
    pt = svc.create_point(uid, PointCreate(project_id=proj.id, line=line, tags=tags or [], metric=metric, status="confirmed"))
    from app.database import Database
    data = Database.load_point_library(uid)
    data["points"][pt.id]["status"] = status
    data["points"][pt.id]["source"] = source
    Database.save_point_library(uid, data)
    return svc.get_point(uid, pt.id)


def _update_decision(pt, confirm=True, **kwargs):
    body = {
        "point_id": pt.id, "expected_version": pt.version, "confirm": confirm,
        "line": "新描述", "tags": None, "metric": None,
    }
    body.update(kwargs)
    return body


class TestCommitUpdates:
    def test_confirm_false_does_not_write(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        before = point_library_row(uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=False)]},
        )
        assert resp.status_code == 200
        assert resp.json()["updated_points"] == []
        assert svc.get_point(uid, pt.id).line == "原描述"
        assert svc.get_point(uid, pt.id).version == pt.version
        assert point_library_row(uid) == before

    def test_confirm_true_updates_and_version_history(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line="新描述", tags=["Python"], metric=None)]},
        )
        assert resp.status_code == 200, resp.text
        updated = resp.json()["updated_points"]
        assert len(updated) == 1
        assert updated[0]["id"] == pt.id
        assert updated[0]["line"] == "新描述"
        assert updated[0]["version"] == pt.version + 1
        assert updated[0]["source"] == "ai_edited_by_human"
        assert len(svc.get_history(uid, pt.id)) == 2
        data = point_library_row(uid)["data"]
        assert data["points"][pt.id]["line"] == "新描述"
        assert data["points"][pt.id]["version"] == pt.version + 1
        assert len(data["history"][pt.id]) == 2

    def test_metric_null_clears(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid, metric="30%")
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line=None, tags=None, metric=None)]},
        )
        assert resp.status_code == 200
        assert resp.json()["updated_points"][0]["metric"] is None
        assert svc.get_point(uid, pt.id).metric is None

    def test_version_conflict_fails(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        before = point_library_row(uid)
        decision = _update_decision(pt, confirm=True, expected_version=pt.version + 5)
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "updates": [decision]})
        assert resp.status_code == 200
        assert resp.json()["updated_points"] == []
        assert resp.json()["failed_items"][0]["reason"] == "conflict"
        assert svc.get_point(uid, pt.id).line == "原描述"
        assert point_library_row(uid) == before

    @pytest.mark.parametrize("status,source", [
        ("confirmed", "human"),
        ("locked", "ai"),
        ("archived", "ai"),
    ])
    def test_ineligible_target_fails(self, auth_client, uid, status, source):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid, status=status, source=source)
        before = point_library_row(uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True)]},
        )
        assert resp.status_code == 200
        assert resp.json()["updated_points"] == []
        assert resp.json()["failed_items"][0]["reason"] == "ineligible"
        assert point_library_row(uid) == before

    def test_missing_point_fails_ineligible(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [{"point_id": "nonexistent", "expected_version": 1, "confirm": True, "line": "x"}]},
        )
        assert resp.status_code == 200
        assert resp.json()["failed_items"][0]["reason"] == "ineligible"

    def test_mixed_with_new_and_partial_failure(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        pt_conflict = _ai_point(svc, uid, line="另一个点")
        project_decision = {
            "client_key": "p0", "action": "new",
            "project": {"name": "新项目", "type": "project"},
            "points": [{"client_key": "p0-pt0", "action": "import", "line": "新点", "tags": [], "metric": None}],
        }
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "projects": [project_decision], "updates": [
                _update_decision(pt, confirm=True, line="更新的描述"),
                _update_decision(pt_conflict, confirm=True, expected_version=99, line="冲突描述"),
            ]},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["created_points"]) == 1
        assert len(body["updated_points"]) == 1
        assert len(body["failed_items"]) == 1
        assert body["failed_items"][0]["reason"] == "conflict"
        assert svc.get_point(uid, pt.id).line == "更新的描述"

    def test_invalid_updates_structure_returns_422(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [{"point_id": "p", "confirm": "maybe", "expected_version": 1}]},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "INVALID_IMPORT_INPUT"
