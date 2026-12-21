"""AI flow point-library behavior: import preview drafts, edits, confirm, and protections."""

import pytest

BASE = "/api/points"


@pytest.fixture
def uid(auth_user):
    return auth_user["user_id"]


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _err(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == "error" and body["code"] == code
    return body


def _project(auth_client, uid):
    return _ok(auth_client.post(f"{BASE}/{uid}/projects", json={"name": "校园二手平台", "type": "campus"}))


def test_human_draft_edit_and_confirm_is_selectable(auth_client, uid):
    project = _project(auth_client, uid)
    draft = _ok(auth_client.post(f"{BASE}/{uid}", json={
        "project_id": project["id"],
        "line": "导入预览的一条",
        "tags": ["Python"],
        "metric": "性能提升 20%",
        "status": "draft",
    }))
    assert (draft["status"], draft["source"], draft["version"]) == ("draft", "human", 1)
    assert draft["id"] in {p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}"))}
    assert draft["id"] not in {p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"status": "confirmed"}))}

    edited = _ok(auth_client.patch(f"{BASE}/{uid}/{draft['id']}", json={
        "line": "  主导平台重构  ",
        "metric": None,
        "expected_version": 1,
    }))
    assert (edited["status"], edited["source"], edited["version"]) == ("draft", "human", 2)
    assert edited["line"] == "主导平台重构"
    assert edited["metric"] is None

    same = _ok(auth_client.patch(f"{BASE}/{uid}/{draft['id']}", json={}))
    assert (same["version"], same["source"]) == (2, "human")

    confirmed = _ok(auth_client.post(f"{BASE}/{uid}/{draft['id']}/status", json={
        "action": "confirm",
        "expected_version": 2,
    }))
    assert (confirmed["status"], confirmed["source"], confirmed["version"]) == ("confirmed", "human", 3)
    assert confirmed["id"] in {p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}"))}
    assert confirmed["id"] in {
        p["id"] for p in _ok(auth_client.get(f"{BASE}/{uid}", params={"status": "confirmed"}))
    }


def test_ai_suggested_point_edited_by_human_then_confirmed(auth_client, uid):
    project = _project(auth_client, uid)
    suggested = _ok(auth_client.post(f"{BASE}/{uid}", json={
        "project_id": project["id"],
        "line": "AI 生成的建议点",
        "tags": ["数据分析"],
        "actor": "ai",
        "status": "confirmed",
    }))
    assert (suggested["status"], suggested["source"], suggested["version"]) == ("suggested", "ai", 1)

    edited = _ok(auth_client.patch(f"{BASE}/{uid}/{suggested['id']}", json={
        "line": "人工修订后的建议点",
        "expected_version": 1,
    }))
    assert (edited["status"], edited["source"], edited["version"]) == (
        "suggested", "ai_edited_by_human", 2
    )

    confirmed = _ok(auth_client.post(f"{BASE}/{uid}/{suggested['id']}/status", json={
        "action": "confirm",
        "expected_version": 2,
    }))
    assert (confirmed["status"], confirmed["source"], confirmed["version"]) == (
        "confirmed", "ai_edited_by_human", 3
    )


def test_archived_point_rejects_edit_and_confirm_without_state_change(auth_client, uid):
    project = _project(auth_client, uid)
    point = _ok(auth_client.post(f"{BASE}/{uid}", json={
        "project_id": project["id"],
        "line": "将被归档的点",
    }))
    archived = _ok(auth_client.post(f"{BASE}/{uid}/{point['id']}/status", json={"action": "archive"}))
    assert (archived["status"], archived["version"]) == ("archived", 2)
    before = _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}"))

    protected = _err(
        auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "尝试修改", "expected_version": 2}),
        409, "POINT_PROTECTED",
    )
    assert protected["details"]["reason"] == "archived"
    invalid = _err(
        auth_client.post(f"{BASE}/{uid}/{point['id']}/status", json={"action": "confirm"}),
        409, "INVALID_STATUS_TRANSITION",
    )
    assert invalid["details"]["status"] == "archived"
    assert _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}")) == before

    stale = _err(
        auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "旧版本修改", "expected_version": 1}),
        409, "VERSION_CONFLICT",
    )
    assert stale["details"]["current_version"] == 2
    assert _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}")) == before


def test_version_conflict_returns_409_and_keeps_state(auth_client, uid):
    project = _project(auth_client, uid)
    point = _ok(auth_client.post(f"{BASE}/{uid}", json={
        "project_id": project["id"],
        "line": "初始内容",
    }))
    edited = _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "更新内容"}))
    assert edited["version"] == 2
    before = _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}"))

    conflict = _err(
        auth_client.patch(f"{BASE}/{uid}/{point['id']}", json={"line": "过期修改", "expected_version": 1}),
        409, "VERSION_CONFLICT",
    )
    assert conflict["details"]["current_version"] == 2
    assert _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}")) == before

    status_conflict = _err(
        auth_client.post(f"{BASE}/{uid}/{point['id']}/status", json={
            "action": "archive", "expected_version": 1,
        }),
        409, "VERSION_CONFLICT",
    )
    assert status_conflict["details"]["current_version"] == 2
    assert _ok(auth_client.get(f"{BASE}/{uid}/{point['id']}")) == before


def test_no_change_patch_does_not_bump_version_or_claim_ai_point(auth_client, uid):
    project = _project(auth_client, uid)
    point = _ok(auth_client.post(f"{BASE}/{uid}", json={
        "project_id": project["id"],
        "line": "AI 建议点",
        "actor": "ai",
    }))
    assert (point["status"], point["source"], point["version"]) == ("suggested", "ai", 1)

    for body in ({}, {"line": None, "tags": None, "project_id": None}):
        same = _ok(auth_client.patch(f"{BASE}/{uid}/{point['id']}", json=body))
        assert (same["version"], same["source"], same["status"]) == (1, "ai", "suggested")
    assert len(_ok(auth_client.get(f"{BASE}/{uid}/{point['id']}/history"))) == 1
