"""默认表达合成助手（任务 1.1，D6 共享助手）"""

from datetime import datetime

from app.db.point_expressions import synthesize_default_expression


def test_synthesizes_a_single_default_expression():
    expr = synthesize_default_expression("用 Python 做了简历导入", ["Python"], "覆盖 3 份简历")
    assert set(expr) == {"id", "line", "tags", "metric", "direction", "is_default", "source", "created_at"}
    assert expr["is_default"] is True
    assert expr["direction"] is None
    assert expr["source"] == "human"
    assert expr["line"] == "用 Python 做了简历导入"
    assert expr["tags"] == ["Python"]
    assert expr["metric"] == "覆盖 3 份简历"


def test_id_is_a_unique_uuid4_string():
    first = synthesize_default_expression("a", [], "m")
    second = synthesize_default_expression("a", [], "m")
    for expr in (first, second):
        assert isinstance(expr["id"], str)
        assert datetime.fromisoformat(expr["created_at"]).tzinfo is not None
    assert first["id"] != second["id"]
    from uuid import UUID

    assert UUID(first["id"]).version == 4
    assert UUID(second["id"]).version == 4


def test_tags_are_copied_not_shared():
    tags = ["Python"]
    expr = synthesize_default_expression("a", tags, "m")
    tags.append("Java")
    assert expr["tags"] == ["Python"]


def test_empty_values_are_accepted():
    expr = synthesize_default_expression("一行描述", [], None)
    assert expr["line"] == "一行描述"
    assert expr["tags"] == []
    assert expr["metric"] is None
