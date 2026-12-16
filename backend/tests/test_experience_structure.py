"""Experience structuring (change workspace-ai): request/response models and output cleaning."""

import asyncio

import pytest
from pydantic import ValidationError

from app.exceptions import ExperienceStructureException


class TestStructureModels:
    def test_request_strips_raw_input(self):
        from app.models.experience_structure import ExperienceStructureRequest

        req = ExperienceStructureRequest(raw_input="  主导数据分析项目  ")
        assert req.raw_input == "主导数据分析项目"

    @pytest.mark.parametrize("value", ["", "   ", "\n\t"])
    def test_request_rejects_blank_raw_input(self, value):
        from app.models.experience_structure import ExperienceStructureRequest

        with pytest.raises(ValidationError):
            ExperienceStructureRequest(raw_input=value)

    def test_request_length_limit_is_inclusive(self):
        from app.models.experience_structure import ExperienceStructureRequest

        ExperienceStructureRequest(raw_input="a" * 10000)
        with pytest.raises(ValidationError):
            ExperienceStructureRequest(raw_input="a" * 10001)

    def test_request_rejects_extra_fields(self):
        from app.models.experience_structure import ExperienceStructureRequest

        with pytest.raises(ValidationError):
            ExperienceStructureRequest(raw_input="x", extra=1)

    def test_lenient_llm_model_accepts_any_fields_and_null_points(self):
        from app.models.experience_structure import LLMExperienceDraft

        draft = LLMExperienceDraft(project={"name": "P", "type": 7}, points=None)
        assert draft.points == []
        empty = LLMExperienceDraft()
        assert empty.project is None and empty.points == []


class TestCleanExperienceDraft:
    def test_cleans_project_and_points(self):
        from app.models.experience_structure import LLMExperienceDraft
        from app.modules.data_entry.experience_service import clean_experience_draft

        raw = LLMExperienceDraft(
            project={
                "name": "  校园二手平台  ",
                "organization": "某大学",
                "role": 123,
                "time": None,
                "type": "unknown-type",
            },
            points=[
                {
                    "line": "  主导\n平台重构  ",
                    "tags": [" Python ", "FastAPI", "Python", "", 3, "x" * 21, "a", "b", "c"],
                    "metric": "  性能提升 30%  ",
                },
                {
                    "line": "主导 平台重构",
                    "tags": ["dup"],
                    "metric": "should drop duplicate",
                },
                {
                    "line": "   ",
                    "tags": [],
                },
                {
                    "line": "y" * 2001,
                    "tags": [],
                },
                "not a dict",
                {
                    "line": 42,
                    "tags": [],
                },
                {
                    "line": "清理无效标签和指标",
                    "tags": "not-a-list",
                    "metric": "  ",
                },
                {
                    "line": "第二条有效点",
                    "tags": ["数据分析", "看板"],
                    "metric": "m" * 101,
                },
            ],
        )

        result = clean_experience_draft(raw)

        assert result.project.name == "校园二手平台"
        assert result.project.organization == "某大学"
        assert result.project.role == ""
        assert result.project.time == ""
        assert result.project.type == "other"
        lines = [point.line for point in result.points]
        assert lines == ["主导 平台重构", "清理无效标签和指标", "第二条有效点"]
        first, third_line_point, fourth = result.points
        assert first.tags == ["Python", "FastAPI", "a", "b", "c"]
        assert first.metric == "性能提升 30%"
        assert third_line_point.tags == []
        assert third_line_point.metric is None
        assert fourth.metric is None

    def test_keeps_valid_project_type_and_up_to_ten_points(self):
        from app.models.experience_structure import LLMExperienceDraft
        from app.modules.data_entry.experience_service import clean_experience_draft

        raw = LLMExperienceDraft(
            project={"name": "项目", "organization": "", "role": "", "time": "", "type": "research"},
            points=[{"line": f"第 {i} 条", "tags": []} for i in range(12)],
        )
        result = clean_experience_draft(raw)
        assert result.project.type == "research"
        assert len(result.points) == 10
        assert result.points[0].line == "第 0 条"

    @pytest.mark.parametrize("project", [None, "not object", [], {}, {"name": "   "}, {"name": 7}])
    def test_bad_project_is_invalid_output(self, project):
        from app.models.experience_structure import LLMExperienceDraft
        from app.modules.data_entry.experience_service import clean_experience_draft

        raw = LLMExperienceDraft(project=project, points=[{"line": "有效点", "tags": []}])
        with pytest.raises(ExperienceStructureException) as err:
            clean_experience_draft(raw)
        exc = err.value
        assert exc.status_code == 502
        assert exc.code == "LLM_FAILED"
        assert exc.message == "The LLM call failed (invalid_output)"
        assert exc.details == {"reason": "invalid_output"}

    def test_no_valid_points_is_invalid_output(self):
        from app.models.experience_structure import LLMExperienceDraft
        from app.modules.data_entry.experience_service import clean_experience_draft

        raw = LLMExperienceDraft(
            project={"name": "项目", "type": "project"},
            points=[{"line": " ", "tags": []}, {"line": 1, "tags": []}, "bad"],
        )
        with pytest.raises(ExperienceStructureException) as err:
            clean_experience_draft(raw)
        assert err.value.details == {"reason": "invalid_output"}

    def test_service_calls_gateway_with_experience_structuring_purpose(self, monkeypatch):
        from app.modules.data_entry import experience_service
        from app.models.experience_structure import LLMExperienceDraft

        calls = []

        async def fake_structured(purpose, response_model, messages, **kwargs):
            calls.append((purpose, response_model, messages))
            return LLMExperienceDraft(
                project={"name": "项目", "type": "internship"},
                points=[{"line": "完成实验", "tags": ["实验"], "metric": "提升 10%"}],
            )

        monkeypatch.setattr(experience_service.llm_gateway, "structured", fake_structured)
        result = asyncio.run(experience_service.ExperienceService.structure_experience("原始经历"))
        assert result.project.name == "项目"
        assert result.points[0].line == "完成实验"
        assert calls[0][0] == "experience_structuring"
        assert calls[0][1] is LLMExperienceDraft
        assert "原始经历" in str(calls[0][2])
