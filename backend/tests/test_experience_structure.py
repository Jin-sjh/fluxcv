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
            calls.append((purpose, response_model, messages, kwargs))
            return LLMExperienceDraft(
                project={"name": "项目", "type": "internship"},
                points=[{"line": "完成实验", "tags": ["实验"], "metric": "提升 10%"}],
            )

        monkeypatch.setattr(experience_service.llm_gateway, "structured", fake_structured)
        result = asyncio.run(
            experience_service.ExperienceService.structure_experience(
                "原始经历", user_id="u1"
            )
        )
        assert result.project.name == "项目"
        assert result.points[0].line == "完成实验"
        assert calls[0][0] == "experience_structuring"
        assert calls[0][1] is LLMExperienceDraft
        assert "原始经历" in str(calls[0][2])
        assert calls[0][3]["user_id"] == "u1"

    def test_service_passes_through_insufficient_credits(self, monkeypatch):
        from app.exceptions import InsufficientCredits
        from app.modules.data_entry import experience_service

        async def boom(purpose, response_model, messages, **kwargs):
            raise InsufficientCredits(0)

        monkeypatch.setattr(experience_service.llm_gateway, "structured", boom)
        with pytest.raises(InsufficientCredits) as err:
            asyncio.run(
                experience_service.ExperienceService.structure_experience(
                    "原始经历", user_id="u1"
                )
            )
        assert err.value.status_code == 402
        assert err.value.code == "INSUFFICIENT_CREDITS"
        assert err.value.details == {"balance": 0, "required": 1}


class TestStructureRoute:
    URL = "/api/experience/structure"

    def test_json_request_returns_project_and_points_without_writing_old_experience(self, auth_client, monkeypatch):
        from app.models.experience_structure import LLMExperienceDraft
        from app.services import llm_gateway

        async def fake_structured(purpose, response_model, messages, **kwargs):
            return LLMExperienceDraft(
                project={"name": "校园二手平台", "organization": "某大学", "role": "开发者",
                         "time": "2024", "type": "project"},
                points=[
                    {"line": "主导平台重构", "tags": ["Python"], "metric": "性能提升 30%"},
                    {"line": "设计推荐模块", "tags": ["推荐系统"], "metric": None},
                ],
            )

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        before = auth_client.get(self.URL).json()
        resp = auth_client.post(self.URL, json={"raw_input": "  一段经历原文  "})
        assert resp.status_code == 200
        assert resp.json() == {
            "project": {"name": "校园二手平台", "organization": "某大学", "role": "开发者",
                        "time": "2024", "type": "project"},
            "points": [
                {"line": "主导平台重构", "tags": ["Python"], "metric": "性能提升 30%"},
                {"line": "设计推荐模块", "tags": ["推荐系统"], "metric": None},
            ],
        }
        assert auth_client.get(self.URL).json() == before

    @pytest.mark.parametrize("payload", [
        {},
        {"raw_input": ""},
        {"raw_input": "   "},
        {"raw_input": "a" * 10001},
        {"raw_input": "ok", "extra": 1},
        {"raw_input": "ok", "user_id": "someone-else"},
    ])
    def test_invalid_body_returns_422_without_calling_llm(self, auth_client, monkeypatch, payload):
        from app.services import llm_gateway

        calls = []

        async def fake_structured(*args, **kwargs):
            calls.append(args)

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = auth_client.post(self.URL, json=payload)
        assert resp.status_code == 422
        assert calls == []

    def test_malformed_json_returns_422_without_calling_llm(self, auth_client, monkeypatch):
        from app.services import llm_gateway

        calls = []

        async def fake_structured(*args, **kwargs):
            calls.append(args)

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = auth_client.post(self.URL, content=b"{not-json",
                           headers={"Content-Type": "application/json"})
        assert resp.status_code == 422
        assert calls == []

    def test_no_admin_token_returns_401(self):
        from fastapi.testclient import TestClient
        from app.main import app

        resp = TestClient(app).post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 401

    def test_without_api_key_returns_503(self, auth_client):
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 503
        body = resp.json()
        assert body["code"] == "LLM_NOT_CONFIGURED"
        assert body["message"] == "The LLM is not configured: set FLUXCV_API_KEY"

    def _use_completion(self, monkeypatch, behavior):
        import types
        from app.services import llm_service

        class Completions:
            def __init__(self):
                self.calls = []

            async def create(self, **kwargs):
                self.calls.append(kwargs)
                if callable(behavior):
                    return await behavior()
                if isinstance(behavior, BaseException):
                    raise behavior
                return behavior

        comp = Completions()
        client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=comp))
        monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)
        return comp

    @staticmethod
    def _reply(content, usage=None):
        import types

        u = None
        if usage is not None:
            u = types.SimpleNamespace(
                prompt_tokens=usage[0],
                completion_tokens=usage[1],
                total_tokens=sum(usage),
                completion_details=None,
                prompt_tokens_details=None,
            )
        return types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=content))],
            usage=u,
        )

    def _configure_llm(self, monkeypatch, key="test-key-abc123"):
        from app.config import settings

        monkeypatch.setattr(settings, "FLUXCV_API_KEY", key)
        monkeypatch.setenv("LLM_PURPOSE_EXPERIENCE_STRUCTURING_MAX_ATTEMPTS", "1")

    def test_invalid_llm_json_returns_502_invalid_output_without_echo(self, auth_client, monkeypatch):
        self._configure_llm(monkeypatch)
        self._use_completion(monkeypatch, self._reply("UPSTREAM-RAW-MARKER not json"))
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        body = resp.json()
        assert body["code"] == "LLM_FAILED" and body["details"] == {"reason": "invalid_output"}
        assert body["message"] == "The LLM call failed (invalid_output)"
        assert "UPSTREAM-RAW-MARKER" not in resp.text

    def test_empty_after_cleaning_returns_502_invalid_output(self, auth_client, monkeypatch):
        import json as _json

        self._configure_llm(monkeypatch)
        self._use_completion(monkeypatch, self._reply(_json.dumps({
            "project": {"name": "项目", "type": "project"},
            "points": [{"line": "   "}],
        })))
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        assert resp.json()["details"] == {"reason": "invalid_output"}

    def test_upstream_error_returns_502_and_hides_secret_and_text(self, auth_client, monkeypatch, caplog):
        import logging

        key = "sk-test-secret-abc12345"
        marker = "https://upstream.example/secret-path"
        self._configure_llm(monkeypatch, key=key)

        async def boom():
            raise RuntimeError(f"bad auth {key} at {marker}")

        self._use_completion(monkeypatch, boom)
        caplog.set_level(logging.DEBUG)
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        body = resp.json()
        assert body["code"] == "LLM_FAILED" and body["details"] == {"reason": "upstream_error"}
        assert body["message"] == "The LLM call failed (upstream_error)"
        assert key not in resp.text and marker not in resp.text
        assert key not in caplog.text

    def test_timeout_returns_502_timeout(self, auth_client, monkeypatch):
        import asyncio

        self._configure_llm(monkeypatch)
        monkeypatch.setenv("LLM_PURPOSE_EXPERIENCE_STRUCTURING_TIMEOUT", "0.05")

        async def hang():
            await asyncio.sleep(5)

        self._use_completion(monkeypatch, hang)
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        body = resp.json()
        assert body["code"] == "LLM_FAILED" and body["details"] == {"reason": "timeout"}

    @pytest.mark.parametrize("cause", ["auth_failed", "model_not_found", "bad_request", "upstream_error"])
    def test_gateway_upstream_causes_are_502_upstream_error(self, auth_client, monkeypatch, cause):
        from app.services import llm_gateway
        from app.services.llm_errors import GatewayError

        self._configure_llm(monkeypatch)

        async def boom(purpose, response_model, messages, **kwargs):
            raise GatewayError(cause=cause, detail="upstream 401 model secret")

        monkeypatch.setattr(llm_gateway, "structured", boom)
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        body = resp.json()
        assert body["code"] == "LLM_FAILED" and body["details"] == {"reason": "upstream_error"}
        assert body["message"] == "The LLM call failed (upstream_error)"
        assert "secret" not in resp.text and "401" not in resp.text

    @pytest.mark.parametrize("message", [
        "validation error for LLMExperienceDraft",
        "Failed to parse JSON",
        "Empty response",
        "must be a mapping",
    ])
    def test_upstream_text_hints_are_not_invalid_output(self, auth_client, monkeypatch, message):
        from app.services import llm_gateway

        self._configure_llm(monkeypatch)

        async def boom(purpose, response_model, messages, **kwargs):
            raise RuntimeError(message)

        monkeypatch.setattr(llm_gateway, "structured", boom)
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 502
        assert resp.json()["details"] == {"reason": "upstream_error"}

    def test_route_charges_the_session_user(self, auth_client, auth_user, monkeypatch):
        import json as _json

        from app.config import settings
        from db_helpers import (
            credit_transaction_rows,
            usage_rows,
            wallet_rows,
        )

        self._configure_llm(monkeypatch)
        self._use_completion(
            monkeypatch,
            self._reply(
                _json.dumps({
                    "project": {"name": "项目", "type": "project"},
                    "points": [{"line": "完成整理", "tags": [], "metric": None}],
                }),
                usage=(100, 50),
            ),
        )
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 200
        uid = auth_user["user_id"]
        assert wallet_rows()[0]["balance"] == 99
        transactions = credit_transaction_rows(uid)
        assert [row["action"] for row in transactions] == ["signup", "usage"]
        charge = transactions[1]
        assert charge["delta"] == -1
        assert charge["balance_after"] == 99
        assert charge["purpose"] == "experience_structuring"
        assert charge["model"] == settings.INSTRUCTOR_MODEL
        assert charge["total_tokens"] == 150
        rows = usage_rows()
        assert len(rows) == 1
        assert rows[0]["purpose"] == "experience_structuring"
        assert rows[0]["total_tokens"] == 150
        assert charge["usage_event_id"] == rows[0]["id"]

    def test_insufficient_credits_returns_402_without_upstream(
        self, auth_client, auth_user, monkeypatch
    ):
        import json as _json

        from db_helpers import (
            credit_transaction_rows,
            ensure_wallet,
            usage_rows,
            wallet_rows,
        )

        uid = auth_user["user_id"]
        ensure_wallet(uid, 0)
        self._configure_llm(monkeypatch)
        comp = self._use_completion(
            monkeypatch,
            lambda: self._reply(_json.dumps({
                "project": {"name": "项目", "type": "project"},
                "points": [{"line": "完成整理", "tags": [], "metric": None}],
            })),
        )
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 402
        body = resp.json()
        assert body["code"] == "INSUFFICIENT_CREDITS"
        assert body["message"] == "积分不足，请联系管理员调整后再试"
        assert body["details"] == {"balance": 0, "required": 1}
        assert comp.calls == []
        assert usage_rows() == []
        assert credit_transaction_rows(uid) == []
        assert wallet_rows()[0]["balance"] == 0

    def test_local_provider_without_key_is_not_503(self, auth_client, monkeypatch):
        import json as _json
        import types

        from app.config import settings
        from app.services import llm_service

        monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
        monkeypatch.setattr(settings, "FLUXCV_PROVIDER", "ollama")
        monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "http://localhost:11434/v1")

        async def create(**kwargs):
            content = _json.dumps({
                "project": {"name": "本地项目", "type": "project"},
                "points": [{"line": "完成本地整理", "tags": [], "metric": None}],
            }, ensure_ascii=False)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(
                message=types.SimpleNamespace(content=content))])

        fake = types.SimpleNamespace(chat=types.SimpleNamespace(
            completions=types.SimpleNamespace(create=create)))
        monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: fake)
        resp = auth_client.post(self.URL, json={"raw_input": "一段经历"})
        assert resp.status_code == 200
        assert resp.json()["project"]["name"] == "本地项目"
