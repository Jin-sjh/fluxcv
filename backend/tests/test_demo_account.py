"""演示账号启动预置（user-auth 任务 1.7，Decision 8）。

启动（lifespan）在开关开启且密码非空时确保 `demo` 账号存在：固定
`user_demo_showcase`、`is_demo=true`，重复启动只同步密码哈希与 `is_demo`，
不动 `active_sessions` 与 `password_version`；登录侧对 `is_demo` 账号再查
运行时开关。
"""

from datetime import timezone

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import accounts
from app.services.accounts import (
    DEMO_USER_ID,
    find_account_by_username,
    record_session,
)
from db_helpers import account_rows

PASSWORD = "demo-pass-1"


def _startup(**demo_settings):
    """进入一次 lifespan 启动段（monkeypatch 由调用方管理）。"""
    with TestClient(app):
        pass


def test_disabled_creates_no_account(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", False)
    _startup()
    assert find_account_by_username("demo") is None


def test_enabled_creates_loginable_demo(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", PASSWORD)
    _startup()

    account = find_account_by_username("demo")
    assert account is not None
    assert account["is_demo"] is True
    assert account["status"] == "active"
    assert account["disabled_at"] is None
    assert account["disabled_reason"] is None
    assert account["user_id"] == DEMO_USER_ID
    rows = account_rows()
    assert len(rows) == 1
    assert rows[0]["username_lower"] == "demo"
    assert rows[0]["user_id"] == DEMO_USER_ID
    assert rows[0]["is_demo"] is True

    response = client.post(
        "/api/auth/login", json={"username": "demo", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user_id"] == DEMO_USER_ID


def test_rerun_syncs_password_without_touching_sessions_or_version(
    client, monkeypatch
):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", PASSWORD)
    _startup()
    record_session("demo", "sid-keep")
    before = find_account_by_username("demo")
    assert before["active_sessions"] == ["sid-keep"]

    monkeypatch.setattr(
        settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-2"
    )
    _startup()

    after = find_account_by_username("demo")
    assert after["password_version"] == before["password_version"]
    assert after["active_sessions"] == ["sid-keep"]
    row = account_rows()[0]
    assert row["user_id"] == DEMO_USER_ID
    assert row["password_version"] == before["password_version"]
    assert row["active_sessions"] == ["sid-keep"]
    response = client.post(
        "/api/auth/login", json={"username": "demo", "password": "demo-pass-2"}
    )
    assert response.status_code == 200


def test_rerun_preserves_manual_disabled_status_and_details(monkeypatch):
    from app.db.connection import get_connection
    from app.services.accounts import verify_password

    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", PASSWORD)
    _startup()
    record_session("demo", "sid-keep")
    with get_connection() as connection:
        connection.execute(
            "UPDATE accounts SET status = 'disabled', "
            "disabled_at = '2026-02-03T04:05:06+00:00', "
            "disabled_reason = 'manual hold' WHERE username_lower = 'demo'"
        )

    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-2")
    _startup()

    account = find_account_by_username("demo")
    assert account["status"] == "disabled"
    assert account["disabled_at"] == "2026-02-03T04:05:06+00:00"
    assert account["disabled_reason"] == "manual hold"
    assert account["is_demo"] is True
    assert account["password_version"] == 1
    assert account["active_sessions"] == ["sid-keep"]
    assert verify_password(account, "demo-pass-2") is True
    row = account_rows()[0]
    assert row["status"] == "disabled"
    assert row["disabled_reason"] == "manual hold"
    assert row["disabled_at"].astimezone(timezone.utc).isoformat() == (
        "2026-02-03T04:05:06+00:00"
    )


def test_restart_keeps_manual_disabled_demo_and_blocks_login(
    client, monkeypatch
):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", PASSWORD)
    _startup()
    account = find_account_by_username("demo")
    accounts.disable_account(account["user_id"], "manual hold")
    disabled_before = find_account_by_username("demo")
    assert disabled_before["status"] == "disabled"
    assert disabled_before["password_version"] == 2

    monkeypatch.setattr(
        settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-2"
    )
    _startup()

    after = find_account_by_username("demo")
    assert after["status"] == "disabled"
    assert after["disabled_at"] == disabled_before["disabled_at"]
    assert after["disabled_reason"] == "manual hold"
    assert after["password_version"] == 2
    assert after["active_sessions"] == []
    blocked = client.post(
        "/api/auth/login", json={"username": "demo", "password": "demo-pass-2"}
    )
    assert blocked.status_code == 401
    assert blocked.json()["code"] == "INVALID_CREDENTIALS"
    assert "token" not in blocked.json()

    accounts.enable_account(account["user_id"], "appeal accepted")
    ok = client.post(
        "/api/auth/login", json={"username": "demo", "password": "demo-pass-2"}
    )
    assert ok.status_code == 200
    assert ok.json()["user_id"] == DEMO_USER_ID


def test_blank_password_warns_and_creates_nothing(monkeypatch, caplog):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "   ")
    with caplog.at_level("WARNING", logger="app.services.accounts"):
        _startup()
    assert find_account_by_username("demo") is None
    assert any(
        "demo" in rec.message.lower() for rec in caplog.records
    )


def test_demo_login_requires_runtime_switch(client, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", PASSWORD)
    _startup()

    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", False)
    disabled = client.post(
        "/api/auth/login", json={"username": "demo", "password": PASSWORD}
    )
    assert disabled.status_code == 401
    assert disabled.json()["code"] == "INVALID_CREDENTIALS"

    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    enabled = client.post(
        "/api/auth/login", json={"username": "demo", "password": PASSWORD}
    )
    assert enabled.status_code == 200
