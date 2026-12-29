"""Gateway credit billing and admission tests (change credits-billing)."""

import asyncio
import logging
import types

import pytest
from pydantic import BaseModel

from app.config import settings
from app.exceptions import InsufficientCredits
from app.services import accounts, credits, llm_gateway, llm_service
from app.services.llm_gateway import BILLABLE_PURPOSES, GatewayError
from db_helpers import (
    credit_transaction_rows,
    ensure_wallet,
    usage_rows,
    wallet_rows,
)

TEST_KEY = "test-key-abcdef123"
PASSWORD = "super-secret-1"
MESSAGES = [{"role": "user", "content": "x"}]


class Out(BaseModel):
    value: int


def _resp(content, usage=None, *, total_tokens=None):
    msg = types.SimpleNamespace(content=content)
    choice = types.SimpleNamespace(message=msg, finish_reason=None)
    u = None
    if usage is not None:
        u = types.SimpleNamespace(
            prompt_tokens=usage[0],
            completion_tokens=usage[1],
            total_tokens=total_tokens,
            completion_details=None,
            prompt_tokens_details=None,
        )
    return types.SimpleNamespace(choices=[choice], usage=u)


class FakeAsyncCompletions:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, BaseException):
            raise item
        if callable(item):
            return await item()
        return item


def _async_client(script):
    comp = FakeAsyncCompletions(script)
    return types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=comp)
    ), comp


def _use_async(monkeypatch, script):
    client, comp = _async_client(script)
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)
    return comp


class FakeSyncCompletions:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.reply, BaseException):
            raise self.reply
        return self.reply


def _use_sync(monkeypatch, reply):
    comp = FakeSyncCompletions(reply)
    seen = {}

    class Client:
        chat = types.SimpleNamespace(completions=comp)

        def with_options(self, **kwargs):
            seen.update(kwargs)
            return self

    client = Client()
    monkeypatch.setattr(llm_service, "get_sync_openai_client", lambda: client)
    return comp


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", TEST_KEY)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "gpt-4o-mini")
    monkeypatch.setattr(settings, "INSTRUCTOR_MODEL", "gpt-4o-mini")

    async def no_wait(seconds):
        return None

    monkeypatch.setattr(llm_gateway, "_pause_async", no_wait)
    monkeypatch.setattr(llm_gateway, "_pause_sync", lambda seconds: None)


def _create_account(username="alice"):
    return accounts.create_account(username, PASSWORD)


def _create_demo():
    return accounts.create_account(
        "demo",
        PASSWORD,
        user_id=accounts.DEMO_USER_ID,
        is_demo=True,
    )


def _ledger_actions(uid):
    return [row["action"] for row in credit_transaction_rows(uid)]


def test_billable_purposes_are_the_five_active_business_purposes():
    assert BILLABLE_PURPOSES == {
        "resume_selection",
        "gap_fill",
        "experience_structuring",
        "resume_import",
        "resume_import_suggestions",
    }
    assert "connection_test" not in BILLABLE_PURPOSES
    assert "point_tagging" not in BILLABLE_PURPOSES


def test_billable_success_with_user_charges_and_links_usage_row(env, monkeypatch):
    uid = _create_account()["user_id"]
    _use_async(
        monkeypatch,
        [_resp('{"value": 7}', usage=(1200, 300), total_tokens=2500)],
    )

    out = asyncio.run(
        llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
    )

    assert out == Out(value=7)
    usage = usage_rows()
    assert len(usage) == 1
    row = usage[0]
    assert row["purpose"] == "gap_fill"
    assert row["model"] == settings.INSTRUCTOR_MODEL
    assert row["outcome"] == "ok"
    assert row["total_tokens"] == 2500
    assert row["tokens_estimated"] is False

    wallets = wallet_rows()
    assert len(wallets) == 1
    assert wallets[0]["user_id"] == uid
    assert wallets[0]["balance"] == 97

    transactions = credit_transaction_rows(uid)
    assert [item["action"] for item in transactions] == ["signup", "usage"]
    assert transactions[0]["delta"] == 100
    assert transactions[0]["balance_after"] == 100
    charge = transactions[1]
    assert charge["delta"] == -3
    assert charge["balance_after"] == 97
    assert charge["purpose"] == "gap_fill"
    assert charge["model"] == row["model"]
    assert charge["total_tokens"] == 2500
    assert charge["usage_event_id"] == row["id"]
    assert charge["reason"] is None


def test_missing_usage_is_estimated_and_billed(env, monkeypatch):
    uid = _create_account()["user_id"]
    content = '{"value": 7}'
    prompt = "abcd" * 5
    _use_async(monkeypatch, [_resp(content)])

    out = asyncio.run(
        llm_gateway.structured(
            "gap_fill",
            Out,
            [{"role": "user", "content": prompt}],
            user_id=uid,
        )
    )

    assert out == Out(value=7)
    row = usage_rows()[0]
    expected_total = len(prompt) + len(content)
    assert row["tokens_estimated"] is True
    assert row["prompt_tokens"] == len(prompt)
    assert row["completion_tokens"] == len(content)
    assert row["total_tokens"] == expected_total
    assert wallet_rows()[0]["balance"] == 99
    charge = credit_transaction_rows(uid)[-1]
    assert charge["action"] == "usage"
    assert charge["delta"] == -1
    assert charge["total_tokens"] == expected_total


def test_balance_below_one_returns_402_without_calling_upstream(env, monkeypatch):
    uid = _create_account()["user_id"]
    ensure_wallet(uid, 0)
    comp = _use_async(monkeypatch, [_resp('{"value": 7}', usage=(10, 5))])

    with pytest.raises(InsufficientCredits) as info:
        asyncio.run(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )

    assert info.value.status_code == 402
    assert info.value.code == "INSUFFICIENT_CREDITS"
    assert info.value.details == {"balance": 0, "required": 1}
    assert comp.calls == []
    assert usage_rows() == []
    assert credit_transaction_rows(uid) == []
    assert wallet_rows()[0]["balance"] == 0


def test_not_configured_failure_keeps_signup_only(env, monkeypatch):
    uid = _create_account()["user_id"]
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)

    with pytest.raises(GatewayError) as info:
        asyncio.run(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )

    assert info.value.kind == "not_configured"
    assert wallet_rows()[0]["balance"] == 100
    assert _ledger_actions(uid) == ["signup"]
    assert usage_rows()[-1]["outcome"] == "not_configured"
    assert wallet_rows()[0]["balance"] == 100


def test_timeout_failure_keeps_signup_only(env, monkeypatch):
    uid = _create_account()["user_id"]
    monkeypatch.setenv("LLM_PURPOSE_GAP_FILL_TIMEOUT", "0.05")

    async def hang():
        await asyncio.sleep(10)

    comp = _use_async(monkeypatch, [hang])
    with pytest.raises(GatewayError) as info:
        asyncio.run(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )

    assert info.value.kind == "timeout"
    assert len(comp.calls) == 1
    assert _ledger_actions(uid) == ["signup"]
    assert wallet_rows()[0]["balance"] == 100
    assert usage_rows()[-1]["outcome"] == "timeout"


def test_upstream_and_invalid_output_failures_never_add_usage_ledger(
    env, monkeypatch
):
    uid = _create_account()["user_id"]

    _use_async(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(GatewayError) as upstream:
        asyncio.run(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )
    assert upstream.value.kind == "upstream_error"
    assert _ledger_actions(uid) == ["signup"]
    assert wallet_rows()[0]["balance"] == 100
    assert usage_rows()[-1]["outcome"] == "upstream_error"

    _use_async(monkeypatch, [_resp("not json")])
    with pytest.raises(GatewayError) as invalid:
        asyncio.run(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )
    assert invalid.value.kind == "invalid_output"
    assert _ledger_actions(uid) == ["signup"]
    assert wallet_rows()[0]["balance"] == 100
    assert usage_rows()[-1]["outcome"] == "invalid_output"


def test_cancelled_call_keeps_signup_only(env, monkeypatch):
    uid = _create_account()["user_id"]
    started = asyncio.Event()

    async def hang():
        started.set()
        await asyncio.sleep(10)

    _use_async(monkeypatch, [hang])

    async def run_and_cancel():
        task = asyncio.create_task(
            llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run_and_cancel())

    assert _ledger_actions(uid) == ["signup"]
    assert wallet_rows()[0]["balance"] == 100
    assert usage_rows()[-1]["outcome"] == "cancelled"


def test_internal_retry_success_charges_once_and_writes_one_usage_row(
    env, monkeypatch
):
    uid = _create_account()["user_id"]
    comp = _use_async(
        monkeypatch,
        [
            RuntimeError("transient"),
            _resp('{"value": 3}', usage=(1100, 400)),
        ],
    )

    out = asyncio.run(
        llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
    )

    assert out == Out(value=3)
    assert len(comp.calls) == 2
    usage = usage_rows()
    assert len(usage) == 1
    assert usage[0]["outcome"] == "ok"
    assert usage[0]["attempts"] == 2
    assert usage[0]["total_tokens"] == 1500
    assert wallet_rows()[0]["balance"] == 98
    transactions = credit_transaction_rows(uid)
    assert [row["action"] for row in transactions] == ["signup", "usage"]
    assert transactions[1]["delta"] == -2
    assert transactions[1]["balance_after"] == 98
    assert transactions[1]["usage_event_id"] == usage[0]["id"]


def test_non_billable_purposes_and_missing_user_only_record_usage(
    env, monkeypatch
):
    uid = _create_account()["user_id"]

    _use_async(monkeypatch, [_resp("OK", usage=(10, 5))])
    assert asyncio.run(
        llm_gateway.text("connection_test", MESSAGES, user_id=uid)
    ) == "OK"
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []

    _use_async(monkeypatch, [_resp('{"value": 1}', usage=(10, 5))])
    assert asyncio.run(
        llm_gateway.structured("point_tagging", Out, MESSAGES, user_id=uid)
    ) == Out(value=1)
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []

    _use_async(monkeypatch, [_resp('{"value": 2}', usage=(10, 5))])
    assert asyncio.run(
        llm_gateway.structured("gap_fill", Out, MESSAGES)
    ) == Out(value=2)
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []

    rows = usage_rows()
    assert [row["purpose"] for row in rows] == [
        "connection_test",
        "point_tagging",
        "gap_fill",
    ]
    assert all(row["outcome"] == "ok" for row in rows)


def test_text_sync_billable_with_user_charges(env, monkeypatch):
    uid = _create_account()["user_id"]
    comp = _use_sync(monkeypatch, _resp("hello", usage=(1200, 300)))

    out = llm_gateway.text_sync("gap_fill", MESSAGES, user_id=uid)

    assert out == "hello"
    assert len(comp.calls) == 1
    row = usage_rows()[0]
    assert row["purpose"] == "gap_fill"
    assert row["outcome"] == "ok"
    assert row["total_tokens"] == 1500
    assert wallet_rows()[0]["balance"] == 98
    transactions = credit_transaction_rows(uid)
    assert [item["action"] for item in transactions] == ["signup", "usage"]
    assert transactions[1]["delta"] == -2
    assert transactions[1]["usage_event_id"] == row["id"]


def test_text_sync_admission_blocks_before_client_call(env, monkeypatch):
    uid = _create_account()["user_id"]
    ensure_wallet(uid, 0)

    def should_not_be_called():
        raise AssertionError("sync client must not be requested")

    monkeypatch.setattr(llm_service, "get_sync_openai_client", should_not_be_called)

    with pytest.raises(InsufficientCredits) as info:
        llm_gateway.text_sync("gap_fill", MESSAGES, user_id=uid)

    assert info.value.details == {"balance": 0, "required": 1}
    assert usage_rows() == []
    assert credit_transaction_rows(uid) == []


def test_demo_account_success_is_exempt_and_never_creates_wallet(
    env, monkeypatch
):
    demo = _create_demo()
    uid = demo["user_id"]
    _use_async(monkeypatch, [_resp('{"value": 4}', usage=(5000, 0))])

    out = asyncio.run(
        llm_gateway.structured("gap_fill", Out, MESSAGES, user_id=uid)
    )

    assert out == Out(value=4)
    assert usage_rows()[0]["total_tokens"] == 5000
    assert wallet_rows() == []
    assert credit_transaction_rows(uid) == []


def test_billing_failure_does_not_break_result_or_leak_secrets(
    env, monkeypatch, caplog
):
    uid = _create_account()["user_id"]
    secret_url = "postgresql://fluxcv:secret-pass@db.invalid/fluxcv"

    def boom(*args, **kwargs):
        raise RuntimeError(
            f"{TEST_KEY} PROMPT-SECRET-123 ANSWER-SECRET-456 {secret_url}"
        )

    monkeypatch.setattr(credits, "record_usage_and_charge", boom)
    _use_async(monkeypatch, [_resp('{"value": 5}', usage=(10, 5))])
    caplog.set_level(logging.DEBUG)

    out = asyncio.run(
        llm_gateway.structured(
            "gap_fill",
            Out,
            [{"role": "user", "content": "PROMPT-SECRET-123"}],
            user_id=uid,
        )
    )

    assert out == Out(value=5)
    assert any(
        "LLM credit/usage record not written" in record.getMessage()
        and "RuntimeError" in record.getMessage()
        for record in caplog.records
    )
    assert TEST_KEY not in caplog.text
    assert "PROMPT-SECRET-123" not in caplog.text
    assert "ANSWER-SECRET-456" not in caplog.text
    assert secret_url not in caplog.text
    assert "secret-pass" not in caplog.text
    assert usage_rows() == []
    assert wallet_rows()[0]["balance"] == 100
    assert _ledger_actions(uid) == ["signup"]
