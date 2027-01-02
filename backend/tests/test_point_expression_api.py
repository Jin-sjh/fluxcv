"""表达管理 HTTP API（/api/points/{uid}/{point_id}/expressions）与软参考方向集只读端点。

约定与 test_point_api.py 相同：auth_client + uid fixtures（conftest），错误断言用
`_err(response, status, code)` 三段式。
"""

import pytest

BASE = "/api/points"

# 软参考方向集（D4：后端常量，不参与校验）
EXPECTED_DIRECTIONS = ["AI 应用", "大模型·LLM", "前端·Web", "AI Infra", "后端·全栈", "数据·算法"]


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _err(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == "error" and body["code"] == code
    return body


def _project(auth_client, uid, name="校园二手平台"):
    return _ok(auth_client.post(f"{BASE}/{uid}/projects", json={"name": name, "type": "campus"}))


def _point(auth_client, uid, project_id, line="搭建交易撮合流程", **kw):
    return _ok(auth_client.post(f"{BASE}/{uid}", json={"project_id": project_id, "line": line, **kw}))


def _expr_id(point_body):
    return point_body["expressions"][0]["id"]


# ---------------------------------------------------------------- 软参考方向集

def test_direction_vocabulary_readonly_endpoint(auth_client):
    body = _ok(auth_client.get(f"{BASE}/directions"))
    assert body == {"directions": EXPECTED_DIRECTIONS}


# ---------------------------------------------------------------- GET 点详情含 expressions

def test_get_point_includes_expressions_and_legacy_fields(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    assert len(point["expressions"]) == 1
    expr = point["expressions"][0]
    assert expr["is_default"] is True
    # 旧字段仍在（镜像）
    assert point["line"] == expr["line"]
    assert point["tags"] == expr["tags"]
    assert point["metric"] == expr["metric"]


# ---------------------------------------------------------------- add

def test_api_add_expression(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    version = point["version"]
    updated = _ok(auth_client.post(
        f"{BASE}/{uid}/{point['id']}/expressions",
        json={"line": "后端·全栈写法", "tags": ["Go"], "metric": "60%", "direction": "后端·全栈"},
    ))
    assert len(updated["expressions"]) == 2
    added = [e for e in updated["expressions"] if not e["is_default"]][0]
    assert added["line"] == "后端·全栈写法"
    assert added["direction"] == "后端·全栈"
    # 人工经 API 追加：表达 source 按点来源派生（human 点 → human），不冒充 AI
    assert added["source"] == "human"
    assert updated["version"] == version + 1


def test_api_add_expression_unknown_point(auth_client, uid):
    _err(auth_client.post(f"{BASE}/{uid}/nope/expressions", json={"line": "x"}), 404, "POINT_NOT_FOUND")


def test_api_delete_last_expression_rejected(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    _err(
        auth_client.delete(f"{BASE}/{uid}/{point['id']}/expressions/{_expr_id(point)}"),
        409,
        "LAST_EXPRESSION",
    )


# ---------------------------------------------------------------- set_default / set_direction

def test_api_set_default_and_direction(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"], line="原写法")
    ex1 = _expr_id(point)
    updated = _ok(auth_client.post(
        f"{BASE}/{uid}/{point['id']}/expressions",
        json={"line": "新写法"},
    ))
    ex2 = [e for e in updated["expressions"] if not e["is_default"]][0]["id"]

    switched = _ok(auth_client.patch(
        f"{BASE}/{uid}/{point['id']}/expressions/{ex2}",
        json={"is_default": True},
    ))
    assert switched["line"] == "新写法"

    directed = _ok(auth_client.patch(
        f"{BASE}/{uid}/{point['id']}/expressions/{ex1}",
        json={"direction": "AI 应用"},
    ))
    by_id = {e["id"]: e for e in directed["expressions"]}
    assert by_id[ex1]["direction"] == "AI 应用"


def test_api_set_direction_out_of_vocab_goes_pending(auth_client, uid):
    from app.database import Database

    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    ex1 = _expr_id(point)
    updated = _ok(auth_client.patch(
        f"{BASE}/{uid}/{point['id']}/expressions/{ex1}",
        json={"direction": "一个词表里不存在的方向"},
    ))
    # 词表外方向保留原文到表达上（AC4）+ 进待归位
    assert updated["expressions"][0]["direction"] == "一个词表里不存在的方向"
    pending = Database.load_point_library(uid)["pending_tags"]
    assert "一个词表里不存在的方向" in {entry["raw"] for entry in pending.values()}


def test_api_patch_unknown_expression(auth_client, uid):
    project = _project(auth_client, uid)
    point = _point(auth_client, uid, project["id"])
    _err(auth_client.patch(f"{BASE}/{uid}/{point['id']}/expressions/nope", json={"direction": "AI 应用"}),
         404, "EXPRESSION_NOT_FOUND")


def test_api_delete_unknown_point_first(auth_client, uid):
    _err(auth_client.patch(f"{BASE}/{uid}/nope/expressions/whatever", json={"direction": "x"}),
         404, "POINT_NOT_FOUND")
