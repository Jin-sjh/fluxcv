"""删除面测试：旧流程接口与旧模块已从后端移除。"""

import importlib
import sys

import pytest

from app.main import app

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
}


@pytest.mark.parametrize("method,path", LEGACY_REQUESTS)
def test_legacy_endpoint_returns_404(client, method, path):
    if method == "GET":
        resp = client.get(path)
    else:
        resp = client.post(path, json={})
    assert resp.status_code == 404


def test_route_table_has_no_legacy_paths():
    registered = set(app.openapi()["paths"])
    assert registered.isdisjoint(LEGACY_ROUTE_PATHS)


@pytest.mark.parametrize("module_name", ["app.modules.resume_gen", "app.services.cache_service"])
def test_legacy_module_is_not_importable(module_name):
    sys.modules.pop(module_name, None)
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module_name)
