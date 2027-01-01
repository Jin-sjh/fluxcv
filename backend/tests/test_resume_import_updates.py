"""
Resume import: commit suggested-update write tests (task 2.4, D2 并存语义)

confirm=false does not write; confirm=true appends a non-default expression via
add_expression (default and other expressions unchanged); conflict/ineligible go
to failed_items.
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

    def test_confirm_true_appends_expression_keeps_default(self, auth_client, uid):
        """D2：确认更新追加非默认表达；默认表达与其他内容不变。"""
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
        # 追加了一条非默认表达
        assert len(updated[0]["expressions"]) == 2
        added = [e for e in updated[0]["expressions"] if not e["is_default"]]
        assert len(added) == 1
        assert added[0]["line"] == "新描述"
        assert added[0]["source"] == "ai"
        assert added[0]["tags"] == ["Python"]
        # 默认表达内容不变（点级镜像仍是原默认）
        assert updated[0]["line"] == "原描述"
        assert updated[0]["version"] == pt.version + 1
        assert updated[0]["source"] == "ai_edited_by_human"
        assert len(svc.get_history(uid, pt.id)) == 2
        data = point_library_row(uid)["data"]
        stored = data["points"][pt.id]
        assert stored["version"] == pt.version + 1
        assert len(stored["expressions"]) == 2
        assert [e for e in stored["expressions"] if e["is_default"]][0]["line"] == "原描述"
        assert len(data["history"][pt.id]) == 2

    def test_confirm_twice_keeps_both_expressions(self, auth_client, uid):
        """AC2：两次确认更新产生两条并存表达。"""
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid, source="ai")
        resp1 = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line="第一版新描述")]},
        )
        assert resp1.status_code == 200, resp1.text
        # 第二次：source 已是 ai_edited_by_human，建议资格放宽后确认仍成功
        pt2 = svc.get_point(uid, pt.id)
        resp2 = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt2, confirm=True, line="第二版新描述")]},
        )
        assert resp2.status_code == 200, resp2.text
        updated = resp2.json()["updated_points"]
        assert len(updated) == 1
        assert len(updated[0]["expressions"]) == 3
        assert updated[0]["version"] == pt.version + 2
        defaults = [e for e in updated[0]["expressions"] if e["is_default"]]
        assert len(defaults) == 1 and defaults[0]["line"] == "原描述"

    def test_direction_written_to_new_expression(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line="新描述", direction="AI 应用")]},
        )
        assert resp.status_code == 200, resp.text
        added = [e for e in resp.json()["updated_points"][0]["expressions"] if not e["is_default"]][0]
        assert added["direction"] == "AI 应用"

    def test_direction_without_direction_field_is_none(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line="新描述")]},
        )
        assert resp.status_code == 200
        added = [e for e in resp.json()["updated_points"][0]["expressions"] if not e["is_default"]][0]
        assert added["direction"] is None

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

    def test_ai_edited_by_human_is_eligible(self, auth_client, uid):
        """D2：ai_edited_by_human 点仍在建议资格内（此处只验 commit 守卫）。"""
        rid = _snapshot(auth_client, uid)
        svc = PointLibraryService()
        pt = _ai_point(svc, uid, source="ai_edited_by_human")
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [_update_decision(pt, confirm=True, line="新描述")]},
        )
        assert resp.status_code == 200, resp.text
        assert len(resp.json()["updated_points"]) == 1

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
        assert svc.get_point(uid, pt.id).line == "原描述"  # 默认不变
        assert len(svc.get_point(uid, pt.id).expressions) == 2  # 表达已追加

    def test_invalid_updates_structure_returns_422(self, auth_client, uid):
        rid = _snapshot(auth_client, uid)
        resp = auth_client.post(
            URL_TEMPLATE.format(uid=uid),
            json={"resume_id": rid, "updates": [{"point_id": "p", "confirm": "maybe", "expected_version": 1}]},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "INVALID_IMPORT_INPUT"
