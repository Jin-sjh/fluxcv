"""回退脚本：把点表达折叠回 v4 之前的旧形状（任务 1.4，D8）"""

import uuid

from app.db.connection import get_connection, jsonb
from app.db.downgrade_point_expressions import main

USER_ID = "user-dg"
T = "2026-01-01T00:00:00+00:00"


def _expr(line, tags, metric, is_default, source="human", direction=None):
    return {
        "id": str(uuid.uuid4()),
        "line": line,
        "tags": list(tags),
        "metric": metric,
        "direction": direction,
        "is_default": is_default,
        "source": source,
        "created_at": T,
    }


def _point(point_id, line, tags, metric, expressions=None):
    p = {
        "id": point_id,
        "project_id": "proj-1",
        "line": line,
        "tags": list(tags),
        "metric": metric,
        "status": "confirmed",
        "source": "human",
        "version": 1,
        "updated_by": "human",
        "created_at": T,
        "updated_at": T,
    }
    if expressions is not None:
        p["expressions"] = expressions
    return p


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
                "created_at": T,
                "updated_at": T,
            }
        },
        "points": {p["id"]: p for p in points},
        "history": {},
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


def _reset() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM point_libraries WHERE user_id = %s", (USER_ID,))


def test_fold_writes_default_back_and_drops_non_default():
    default = _expr("默认表达一行", ["Python"], "指标甲", is_default=True)
    extra = _expr(
        "非默认表达一行", ["LLM"], None, is_default=False,
        source="ai", direction="AI 应用",
    )
    # 点级旧字段是过期镜像，折叠后应以默认表达为准
    _seed(_library([_point("p1", "过期旧字段", ["旧"], "旧指标", [extra, default])]))

    assert main() == 0

    data = _load()
    p = data["points"]["p1"]
    assert p["line"] == "默认表达一行"
    assert p["tags"] == ["Python"]
    assert p["metric"] == "指标甲"
    assert "expressions" not in p
    assert data["dropped_expressions"] == [extra]


def test_fold_single_default_removes_key_without_dropped():
    default = _expr("只有一条默认", ["Go"], None, is_default=True)
    _seed(_library([_point("p1", "只有一条默认", ["Go"], None, [default])]))

    assert main() == 0

    data = _load()
    p = data["points"]["p1"]
    assert p["line"] == "只有一条默认"
    assert p["tags"] == ["Go"]
    assert p["metric"] is None
    assert "expressions" not in p
    assert "dropped_expressions" not in data


def test_fold_ignores_old_shape_points():
    old = _point("p1", "旧形状点", ["Rust"], "指标乙")
    default = _expr("默认表达一行", ["Python"], None, is_default=True)
    extra = _expr("非默认表达一行", ["LLM"], None, is_default=False, source="ai")
    _seed(_library([old, _point("p2", "混合", ["混"], None, [default, extra])]))

    assert main() == 0

    data = _load()
    assert data["points"]["p1"] == old  # 无 expressions 的点原样不动
    p2 = data["points"]["p2"]
    assert p2["line"] == "默认表达一行"
    assert "expressions" not in p2
    assert data["dropped_expressions"] == [extra]


def test_main_is_idempotent():
    default = _expr("默认表达一行", ["Python"], "指标甲", is_default=True)
    extra = _expr("非默认表达一行", ["LLM"], None, is_default=False, source="ai")
    _seed(_library([_point("p1", "旧", ["旧"], "旧", [default, extra])]))

    assert main() == 0
    snapshot = _load()

    # 负例：重复执行不得二次折叠、不得重复追加 dropped_expressions
    assert main() == 0
    assert _load() == snapshot


def test_main_cli_output_contract(capsys):
    default = _expr("默认表达一行", ["Python"], None, is_default=True)
    extra = _expr("非默认表达一行", ["LLM"], None, is_default=False, source="ai")
    _seed(_library([
        _point("p1", "旧", ["旧"], None, [default, extra]),
        _point("p2", "旧形状", ["Rust"], None),
    ]))

    assert main() == 0
    assert capsys.readouterr().out.strip() == (
        "downgraded 1 point(s); 1 expression(s) kept in dropped_expressions"
    )
    _reset()
