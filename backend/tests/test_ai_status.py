"""GET /api/ai/status：会话面 AI 可用性探测（user-auth 任务 1.6）。

探测读与运维面配置同一套 provider 设置（保存/清除 Key、provider 切换同源），
不发起真实模型调用。
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import llm_gateway

PASSWORD = "super-secret-1"


@pytest.fixture(autouse=True)
def _clean_accounts():
    path = settings.DATA_DIR / "accounts.json"
    if path.exists():
        path.unlink()
    yield


@pytest.fixture()
def raw_client():
    return TestClient(app)


@pytest.fixture()
def session_user(client):
    resp = client.post(
        "/api/auth/register",
        json={"username": "ai_status_user", "password": PASSWORD},
    )
    assert resp.status_code == 201
    return resp.json()


def test_requires_session(raw_client):
    """无会话 401（业务面默认拒绝）。"""
    response = raw_client.get("/api/ai/status")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_logged_in_returns_flag_object(client, session_user):
    """已登录返回 {"has_api_key": bool, "llm_available": bool}（A1）。"""
    monkey_key = pytest.MonkeyPatch()
    monkey_key.setattr(settings, "FLUXCV_PROVIDER", "deepseek")
    monkey_key.setattr(settings, "FLUXCV_API_KEY", "sk-status-test")
    try:
        response = client.get(
            "/api/ai/status",
            headers={"Authorization": f"Bearer {session_user['token']}"},
        )
    finally:
        monkey_key.undo()
    assert response.status_code == 200
    body = response.json()
    assert body == {"has_api_key": True, "llm_available": True}


def test_keyless_local_provider_is_available(client, session_user):
    """本地免 Key provider：has_api_key=false 且 llm_available=true。"""
    monkey_key = pytest.MonkeyPatch()
    monkey_key.setattr(settings, "FLUXCV_PROVIDER", "ollama")
    monkey_key.setattr(settings, "FLUXCV_API_KEY", None)
    try:
        response = client.get(
            "/api/ai/status",
            headers={"Authorization": f"Bearer {session_user['token']}"},
        )
    finally:
        monkey_key.undo()
    assert response.status_code == 200
    assert response.json() == {"has_api_key": False, "llm_available": True}


def test_probe_does_not_call_model(client, session_user, monkeypatch):
    """探测只读配置，不发起任何模型调用。"""

    def _forbidden(*args, **kwargs):
        raise AssertionError("ai/status probe must not call the model")

    monkeypatch.setattr(llm_gateway, "check_connection", _forbidden)
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", "deepseek")
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "sk-status-test")
    response = client.get(
        "/api/ai/status",
        headers={"Authorization": f"Bearer {session_user['token']}"},
    )
    assert response.status_code == 200
