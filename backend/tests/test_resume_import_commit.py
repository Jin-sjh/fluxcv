"""
Resume import: commit endpoint tests (task 2.4)

POST /api/import/{user_id}/commit — new, merge, skip, retry reconciliation.
"""

import pytest

from app.models.point import PointCreate, ProjectCreate
from app.modules.point_library.service import PointLibraryService
from app.modules.resume_import.service import save_source
from app.models.resume_import import ImportSourceRequest
from db_helpers import point_library_row

URL_TEMPLATE = "/api/import/{uid}/commit"


def _snapshot(auth_client, uid, text="简历原文"):
    resp = auth_client.post(
        f"/api/import/{uid}/source",
        json={"text": text, "scenario": "internship", "title": "我的简历"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


def _project_decision(client_key="p0", action="new", **kwargs):
    body = {
        "client_key": client_key,
        "action": action,
        "project": {"name": "新项目", "organization": "某公司", "role": "开发", "time": "2024", "type": "project"},
        "points": [
            {"client_key": "p0-pt0", "action": "import", "line": "做了X", "tags": ["Python"], "metric": None},
        ],
    }
    body.update(kwargs)
    return body


class TestCommitStructureValidation:
    @pytest.mark.parametrize("payload", [
        {"resume_id": "r", "projects": [{"client_key": "p", "action": "bogus"}]},
        {"resume_id": "r", "projects": [{"client_key": "p", "action": "new", "project": {"name": "x", "type": "bogus"}}]},
        {"resume_id": "r", "projects": [{"client_key": "p", "action": "new", "unexpected": 1}]},
        {"resume_id": "r", "projects": [{"client_key": "p", "action": "merge", "existing_project_id": 123}]},
        {"resume_id": "r", "unknown_field": 1},
        {"projects": []},
    ])
    def test_invalid_structure_returns_422_without_execute(self, auth_client, uid, payload):
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json=payload)
        assert resp.status_code == 422
        body = resp.json()
        assert body["code"] == "INVALID_IMPORT_INPUT"
        assert "bogus" not in body["message"] and "unexpected" not in body["message"]

    def test_resume_not_found(self, auth_client, uid):
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": "nonexistent", "projects": [_project_decision()]},
        )
        assert resp.status_code == 404
        assert resp.json()["code"] == "RESUME_NOT_FOUND"

    def test_empty_projects_and_updates(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid})
        assert resp.status_code == 200
        assert resp.json()["created_projects"] == []
        assert resp.json()["created_points"] == []
        assert resp.json()["updated_points"] == []
        assert resp.json()["failed_items"] == []


class TestCommitNew:
    def test_create_new_project_and_points(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "projects": [_project_decision()]},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert len(body["created_projects"]) == 1
        cp = body["created_projects"][0]
        assert cp["client_key"] == "p0" and cp["reused_existing"] is False
        assert len(body["created_points"]) == 1
        pt = body["created_points"][0]
        assert pt["project_id"] == cp["project_id"]
        assert pt["status"] == "draft" and pt["source"] == "ai"
        assert pt["version"] == 1
        # Visible via point library draft filter
        pts = auth_client.get(f"/api/points/{uid}", params={"status": "draft"}).json()
        assert any(p["id"] == pt["id"] for p in pts)
        data = point_library_row(uid)["data"]
        assert cp["project_id"] in data["projects"]
        assert pt["id"] in data["points"]

    def test_skip_project_and_points(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        # p0: whole project skipped; p1: new project with only its point skipped
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "projects": [
                _project_decision(action="skip"),
                _project_decision(client_key="p1", points=[
                    {"client_key": "p1-pt0", "action": "skip", "line": "跳过", "tags": [], "metric": None}
                ]),
            ]},
        )
        assert resp.status_code == 200
        # A 'new' project decision still creates the project even if all its points are skipped
        assert len(resp.json()["created_projects"]) == 1
        assert resp.json()["created_points"] == []
        data = point_library_row(uid)["data"]
        assert len(data["projects"]) == 1 and data["points"] == {}

    def test_duplicate_point_skipped(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        decision = _project_decision(points=[
            {"client_key": "p0-pt0", "action": "import", "line": "做了X", "tags": [], "metric": None},
            {"client_key": "p0-pt1", "action": "import", "line": "  做了X  ", "tags": [], "metric": None},
        ])
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": [decision]})
        assert resp.status_code == 200
        assert len(resp.json()["created_points"]) == 1
        assert len(resp.json()["skipped_points"]) == 1


class TestCommitMerge:
    def test_merge_into_existing_project(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        existing = svc.create_project(uid, ProjectCreate(name="已有项目"))
        decision = _project_decision(action="merge", existing_project_id=existing.id)
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": [decision]})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["created_projects"] == []
        assert len(body["created_points"]) == 1
        assert body["created_points"][0]["project_id"] == existing.id
        assert svc.list_projects(uid)[0].name == "已有项目"
        data = point_library_row(uid)["data"]
        assert list(data["projects"]) == [existing.id]
        assert body["created_points"][0]["id"] in data["points"]


class TestCommitPartialFailureAndRetry:
    def test_per_item_invalid_goes_to_failed_items(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        decision = _project_decision(points=[
            {"client_key": "p0-pt0", "action": "import", "line": "有效行", "tags": [], "metric": None},
            {"client_key": "p0-pt1", "action": "import", "line": "   ", "tags": [], "metric": None},
            {"client_key": "p0-pt2", "action": "import", "line": "bad", "tags": [f"t{i}" for i in range(8)], "metric": None},
        ])
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": [decision]})
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["created_points"]) == 1
        assert len(body["failed_items"]) == 2
        assert all(f["reason"] == "invalid_input" for f in body["failed_items"])

    def test_merge_missing_or_foreign_project(self, auth_client, uid, make_user):
        rid = _snapshot(auth_client, uid)
        other_user, _ = make_user()
        svc = PointLibraryService()
        foreign = svc.create_project(other_user["user_id"], ProjectCreate(name="别人的项目"))
        decisions = [
            _project_decision(client_key="p0", action="merge", existing_project_id=None),
            _project_decision(client_key="p1", action="merge", existing_project_id="nonexistent"),
            _project_decision(client_key="p2", action="merge", existing_project_id=foreign.id),
        ]
        resp = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": decisions})
        assert resp.status_code == 200
        reasons = {f["client_key"]: f["reason"] for f in resp.json()["failed_items"]}
        assert reasons["p0"] == "invalid_input"
        assert reasons["p1"] == "not_found"
        assert reasons["p2"] == "not_found"

    def test_retry_reuses_identical_project(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        decision = _project_decision()
        first = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": [decision]})
        assert first.status_code == 200
        created = first.json()["created_projects"][0]
        # Retry same decision: project reused, point deduped
        second = auth_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": rid, "projects": [decision]})
        assert second.status_code == 200
        body = second.json()
        assert body["created_projects"][0]["project_id"] == created["project_id"]
        assert body["created_projects"][0]["reused_existing"] is True
        assert body["created_points"] == []
        assert len(body["skipped_points"]) == 1
        assert len(PointLibraryService().list_projects(uid)) == 1
        data = point_library_row(uid)["data"]
        assert len(data["projects"]) == 1 and len(data["points"]) == 1


class TestCommitAuth:
    def test_unauthenticated(self, client, uid):
        resp = client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": "r"})
        assert resp.status_code == 401

    def test_cross_user(self, client, make_user, uid):
        other_user, other_client = make_user()
        resp = other_client.post(URL_TEMPLATE.format(uid=uid), json={"resume_id": "r"})
        assert resp.status_code == 403
