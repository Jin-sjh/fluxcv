"""版本 4 迁移：存量点逐点补默认表达（任务 1.2，D6）"""

import uuid

from app.db.connection import get_connection, jsonb
from app.db.migrations import apply_migrations

USER_ID = "user-v4"


def _point(point_id: str, line: str, tags, metric, source="human", created_at="2026-01-01T00:00:00+00:00"):
    return {
        "id": point_id,
        "project_id": "proj-1",
        "line": line,
        "tags": list(tags),
        "metric": metric,
        "status": "confirmed",
        "source": source,
        "version": 1,
        "updated_by": "human",
        "created_at": created_at,
        "updated_at": created_at,
    }


def _library(points: list) -> dict:
    return {
        "schema_version": 1,
        "user_id": USER_ID,
        "projects": {
            "proj-1": {
                "id": "proj-1",
                "name": "演示项目",
                "organization": "",
                "role": "",
                "time": "",
                "type": "project",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
            }
        },
        "points": {p["id"]: p for p in points},
        "history": {
            "p1": [
                {
                    "version": 1,
                    "snapshot": dict(points[0]),
                    "actor": "human",
                    "action": "create",
                    "at": "2026-01-01T00:00:00+00:00",
                }
            ]
        },
    }


def _seed(data: dict) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO point_libraries (user_id, data) VALUES (%s, %s)",
            (USER_ID, jsonb(data)),
        )


def _load() -> dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT data FROM point_libraries WHERE user_id = %s", (USER_ID,)
        ).fetchone()
    return row["data"]


def _reset_v4() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM schema_migrations WHERE version = 4")


def test_v4_synthesizes_one_default_expression_per_point():
    points = [
        _point("p1", "用 Python 做了简历导入", ["Python"], "覆盖 3 份简历"),
        _point(
            "p2",
            "微调了一个大模型",
            ["LLM"],
            None,
            source="ai",
            created_at="2026-02-02T00:00:00+00:00",
        ),
    ]
    _seed(_library(points))
    _reset_v4()

    assert apply_migrations() == 4

    data = _load()
    # 点数不变
    assert list(data["points"]) == ["p1", "p2"]
    for point in data["points"].values():
        exprs = point["expressions"]
        assert len(exprs) == 1
        expr = exprs[0]
        assert expr["is_default"] is True
        assert expr["direction"] is None
        assert expr["line"] == point["line"]
        assert expr["tags"] == point["tags"]
        assert expr["metric"] == point["metric"]
        # source/created_at 取点自身值（D6 design L103）
        assert expr["source"] == point["source"]
        assert expr["created_at"] == point["created_at"]
        assert uuid.UUID(expr["id"]).version == 4
        # 旧字段原样保留（成为默认表达镜像）
    # 历史快照不动：不新增 expressions
    for versions in data["history"].values():
        for entry in versions:
            assert "expressions" not in entry["snapshot"]


def test_v4_skips_points_that_already_have_expressions():
    point = _point("p1", "已有表达的旧点", ["Python"], "m")
    existing_id = str(uuid.uuid4())
    point["expressions"] = [
        {
            "id": existing_id,
            "line": point["line"],
            "tags": point["tags"],
            "metric": point["metric"],
            "direction": "AI 应用",
            "is_default": True,
            "source": "ai_edited_by_human",
            "created_at": point["created_at"],
        }
    ]
    _seed(_library([point]))
    _reset_v4()

    assert apply_migrations() == 4

    data = _load()
    exprs = data["points"]["p1"]["expressions"]
    assert len(exprs) == 1
    assert exprs[0]["id"] == existing_id
    assert exprs[0]["source"] == "ai_edited_by_human"
    assert exprs[0]["direction"] == "AI 应用"


def test_v4_reapply_is_idempotent():
    _seed(_library([_point("p1", "幂等检查", ["Python"], "m")]))
    _reset_v4()
    assert apply_migrations() == 4
    snapshot = _load()

    _reset_v4()
    assert apply_migrations() == 4
    assert _load() == snapshot


def test_migrate_cli_output_contract(capsys):
    from app.db.migrate import main

    assert main() == 0
    assert capsys.readouterr().out.strip() == "schema version: 4"
