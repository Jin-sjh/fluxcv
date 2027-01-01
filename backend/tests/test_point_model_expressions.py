"""点模型表达改造（change point-expressions 任务 2.1）：D1 不变量与 Create/Update 语义。"""

import pytest
from pydantic import ValidationError

from app.models.point import (
    ExperiencePoint,
    PointCreate,
    PointExpression,
    PointUpdate,
)


def _expression(**overrides):
    """一条合法的默认表达（D1 形状，8 键）。"""
    base = {
        "id": "expr-1",
        "line": "  主导推荐系统落地  ",
        "tags": [" 推荐 ", "推荐", "Python"],
        "metric": "点击率 +12%",
        "direction": "AI 应用",
        "is_default": True,
        "source": "human",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    base.update(overrides)
    return base


def _point_payload(**overrides):
    base = {
        "id": "point-1",
        "project_id": "proj-1",
        "line": "主导推荐系统落地",
        "tags": ["推荐", "Python"],
        "metric": "点击率 +12%",
        "status": "draft",
        "source": "human",
        "version": 1,
        "updated_by": "human",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    }
    base.update(overrides)
    return base


class TestExpressionsInvariant:
    """不变量：每个点恰好一条 is_default 表达，点级 line/tags/metric 是默认表达镜像。"""

    def test_exactly_one_default_expression(self):
        point = ExperiencePoint(
            **_point_payload(expressions=[_expression(is_default=True)])
        )
        assert len(point.expressions) == 1
        assert point.expressions[0].is_default is True
        assert point.line == "主导推荐系统落地"
        assert point.tags == ["推荐", "Python"]
        assert point.metric == "点击率 +12%"

    def test_rejects_zero_default(self):
        with pytest.raises(ValidationError):
            ExperiencePoint(
                **_point_payload(
                    expressions=[_expression(is_default=False)],
                )
            )

    def test_rejects_two_defaults(self):
        with pytest.raises(ValidationError):
            ExperiencePoint(
                **_point_payload(
                    expressions=[
                        _expression(),
                        _expression(id="expr-2", is_default=True),
                    ]
                )
            )

    def test_blank_expression_line_rejected(self):
        with pytest.raises(ValidationError):
            ExperiencePoint(
                **_point_payload(
                    expressions=[_expression(line="   ")],
                )
            )

    def test_expression_id_must_be_non_blank(self):
        with pytest.raises(ValidationError):
            PointExpression(**_expression(id="  "))

    def test_point_fields_derive_from_default_even_when_caller_passes_different(self):
        point = ExperiencePoint(
            **_point_payload(
                line="调用方自己拼的旧文案",
                tags=["旧的"],
                metric="旧指标",
                expressions=[
                    _expression(
                        line="默认表达自己的文案",
                        tags=["推荐"],
                        metric="转化率 +5%",
                    )
                ],
            )
        )
        assert point.line == "默认表达自己的文案"
        assert point.tags == ["推荐"]
        assert point.metric == "转化率 +5%"
        # 非默认表达不受点级字段影响
        point2 = ExperiencePoint(
            **_point_payload(
                expressions=[
                    _expression(),
                    _expression(id="expr-2", is_default=False, line="另一条表达"),
                ]
            )
        )
        assert point2.expressions[1].line == "另一条表达"

    def test_old_shape_without_expressions_synthesizes_default(self):
        """兼容路径：无 expressions 的旧形状仍可直接构造，自动合成一条默认表达。"""
        point = ExperiencePoint(**_point_payload())
        assert len(point.expressions) == 1
        default = point.expressions[0]
        assert default.is_default is True
        assert default.source == "human"
        assert default.direction is None
        assert default.line == "主导推荐系统落地"
        assert default.tags == ["推荐", "Python"]
        assert default.metric == "点击率 +12%"
        assert default.id
        assert default.created_at
        # 点级镜像与合成表达一致
        assert point.line == default.line
        assert point.tags == default.tags
        assert point.metric == default.metric

    def test_old_shape_with_empty_metric(self):
        point = ExperiencePoint(**_point_payload(metric=None, tags=[]))
        assert point.expressions[0].metric is None
        assert point.expressions[0].tags == []
        assert point.metric is None
        assert point.tags == []


class TestPointCreateSemantics:
    """PointCreate 语义 = 创建点并写入唯一默认表达。"""

    def test_derives_unique_default_expression(self):
        created = PointCreate(
            project_id="proj-1",
            line="  搭建 LLM 应用框架  ",
            tags=["  LLM ", "LangChain"],
            metric="时延 -30%",
        )
        assert created.expressions == [
            PointExpression(
                id=created.expressions[0].id,
                line="搭建 LLM 应用框架",
                tags=["LLM", "LangChain"],
                metric="时延 -30%",
                direction=None,
                is_default=True,
                source="human",
                created_at=created.expressions[0].created_at,
            )
        ]
        assert created.expressions[0].is_default is True
        assert created.expressions[0].source == "human"

    def test_blank_line_still_rejected(self):
        with pytest.raises(ValidationError):
            PointCreate(project_id="proj-1", line="   ")


class TestPointUpdateSemantics:
    """PointUpdate 语义 = 修改默认表达：line/tags/metric 落在默认表达上，非默认表达不受影响。"""

    def test_line_change_lands_on_default_expression(self):
        update = PointUpdate(line="新的默认表达文案")
        assert update.line == "新的默认表达文案"

    def test_update_with_only_line_still_valid(self):
        update = PointUpdate(line="新的默认表达文案", expected_version=3)
        assert update.expected_version == 3
        assert update.tags is None
