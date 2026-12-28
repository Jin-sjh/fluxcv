"""删除面测试：旧流程接口、旧模块与旧 LLM 用途已从后端移除。"""

import asyncio
import importlib
import sys

import pytest
from pydantic import BaseModel

from app.config import settings
from app.main import app
from app.services import llm_gateway, llm_service
from app.services.llm_purposes import UnknownPurposeError
from db_helpers import usage_rows

LEGACY_REQUESTS = [
    ("POST", "/api/chat"),
    ("POST", "/api/chat/extract-star"),
    ("POST", "/api/jd/analyze"),
    ("POST", "/api/match/experiences"),
    ("POST", "/api/match/skills"),
    ("POST", "/api/match/comprehensive"),
    ("POST", "/api/resume/generate"),
    ("POST", "/api/resume/evaluate"),
    ("POST", "/api/optimization/start"),
    ("POST", "/api/optimization/chat"),
    ("POST", "/api/optimization/generate"),
    ("GET", "/api/optimization/legacy-session"),
    ("POST", "/api/optimization/session/create"),
    ("POST", "/api/optimization/session/message"),
    ("POST", "/api/optimization/session/complete"),
    ("POST", "/api/optimization/session/legacy-session/skip"),
    ("GET", "/api/optimization/session/legacy-session"),
    ("POST", "/api/gap/identify"),
    ("POST", "/api/gap/questions"),
    ("POST", "/api/gap/fill"),
    ("POST", "/api/points/user_legacy/migrate"),
    ("GET", "/api/experience/user_legacy"),
    ("POST", "/api/experience/user_legacy"),
    ("DELETE", "/api/experience/user_legacy/exp_0"),
]

LEGACY_ROUTE_PATHS = {
    "/api/chat",
    "/api/chat/extract-star",
    "/api/jd/analyze",
    "/api/match/experiences",
    "/api/match/skills",
    "/api/match/comprehensive",
    "/api/resume/generate",
    "/api/resume/evaluate",
    "/api/optimization/start",
    "/api/optimization/chat",
    "/api/optimization/generate",
    "/api/optimization/{session_id}",
    "/api/optimization/session/create",
    "/api/optimization/session/message",
    "/api/optimization/session/complete",
    "/api/optimization/session/{session_id}/skip",
    "/api/optimization/session/{session_id}",
    "/api/gap/identify",
    "/api/gap/questions",
    "/api/gap/fill",
    "/api/points/{user_id}/migrate",
    "/api/experience/{user_id}",
    "/api/experience/{user_id}/{experience_id}",
}


@pytest.mark.parametrize("method,path", LEGACY_REQUESTS)
def test_legacy_endpoint_returns_404(auth_client, method, path):
    if method == "GET":
        resp = auth_client.get(path)
    elif method == "DELETE":
        resp = auth_client.delete(path)
    else:
        resp = auth_client.post(path, json={})
    if (method, path) == ("POST", "/api/points/user_legacy/migrate"):
        # 路径被保留的点详情路由 /{user_id}/{point_id}（GET/PATCH/DELETE）吸收，返回 405，同为端点不可用
        assert resp.status_code == 405
    else:
        assert resp.status_code == 404


def test_route_table_has_no_legacy_paths():
    registered = set(app.openapi()["paths"])
    assert registered.isdisjoint(LEGACY_ROUTE_PATHS)


@pytest.mark.parametrize("module_name", [
    "app.modules.resume_gen",
    "app.services.cache_service",
    "app.routes.chat",
    "app.routes.optimization",
    "app.routes.resume_gen",
    "app.models.jd",
    "app.models.resume",
    "app.models.optimization",
    "app.models.common",
    "app.modules.point_library.migration",
    "app.modules.data_entry.tagging_service",
])
def test_legacy_module_is_not_importable(module_name):
    sys.modules.pop(module_name, None)
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module_name)


RETIRED_PURPOSES = ["jd_analysis", "gap_star", "semantic_match", "resume_tailor", "optimization"]


class _Out(BaseModel):
    value: int


@pytest.mark.parametrize("purpose", RETIRED_PURPOSES)
@pytest.mark.parametrize("call_name", ["structured", "text", "text_sync"])
def test_retired_purpose_is_rejected_without_model_call_or_usage(
        tmp_path, monkeypatch, purpose, call_name):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "test-key-retired")
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")

    def fail_client():
        raise AssertionError("model client must not be created")

    monkeypatch.setattr(llm_service, "get_async_openai_client", fail_client)
    monkeypatch.setattr(llm_service, "get_sync_openai_client", fail_client)
    messages = [{"role": "user", "content": "x"}]

    with pytest.raises(UnknownPurposeError):
        if call_name == "structured":
            asyncio.run(llm_gateway.structured(purpose, _Out, messages))
        elif call_name == "text":
            asyncio.run(llm_gateway.text(purpose, messages))
        else:
            llm_gateway.text_sync(purpose, messages)

    assert usage_rows() == []
    assert not (tmp_path / "data" / "llm_usage.jsonl").exists()
