"""Usage events: PostgreSQL rows only, never failing the caller."""

import json
from datetime import datetime

import pytest

import app.database as database
from app.config import settings
from app.services import llm_usage
from db_helpers import usage_rows


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setattr(settings, "DATA_DIR", d)
    return d


def _rows():
    return usage_rows()


def test_build_row_is_pure_normalizes_tokens_and_cost(data_dir):
    before = _rows()
    row = llm_usage.build_row(
        purpose="gap_fill",
        model="m1",
        attempts=2,
        outcome="ok",
        prompt_text="abcd" * 5,
        completion_text="xy",
        provider="moonshot",
        latency_ms=12,
    )
    assert _rows() == before
    assert row["prompt_tokens"] == 20
    assert row["completion_tokens"] == 2
    assert row["tokens_estimated"] is True
    assert row["total_tokens"] == 22
    assert row["reasoning_tokens"] is None
    assert row["cached_tokens"] is None
    assert row["provider"] == "moonshot"
    assert row["latency_ms"] == 12
    assert row["cost"] is None and row["currency"] is None
    assert isinstance(row["time"], str) and datetime.fromisoformat(row["time"]).tzinfo is not None


def test_build_row_prefers_explicit_total_tokens_and_explicit_cost(data_dir):
    row = llm_usage.build_row(
        purpose="gap_fill",
        model="m1",
        attempts=1,
        outcome="ok",
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=99,
        cost=0.5,
        currency="USD",
    )
    assert row["prompt_tokens"] == 10 and row["completion_tokens"] == 5
    assert row["total_tokens"] == 99
    assert row["tokens_estimated"] is False
    assert row["cost"] == 0.5 and row["currency"] == "USD"


def test_record_inserts_one_event_row_with_fields(data_dir):
    llm_usage.record(purpose="gap_fill", model="m1", attempts=2, outcome="ok",
                     prompt_tokens=10, completion_tokens=5)
    llm_usage.record(purpose="gap_fill", model="m1", attempts=1, outcome="timeout")
    rows = _rows()
    assert len(rows) == 2
    first = rows[0]
    expected = {
        "time", "purpose", "model", "attempts", "outcome",
        "prompt_tokens", "completion_tokens", "tokens_estimated",
        "total_tokens", "reasoning_tokens", "cached_tokens", "latency_ms",
        "provider", "outcome_reason", "cost", "currency",
    }
    assert expected <= set(first)
    assert isinstance(first["time"], datetime) and first["time"].tzinfo is not None
    assert first["prompt_tokens"] == 10 and first["tokens_estimated"] is False
    assert rows[1]["outcome"] == "timeout"
    assert not (data_dir / "llm_usage.jsonl").exists()


def test_record_does_not_create_usage_file(data_dir):
    assert not data_dir.exists()
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=1, completion_tokens=1)
    assert len(_rows()) == 1
    assert not data_dir.exists()
    assert not hasattr(llm_usage, "FILE_NAME")


def test_estimate_when_usage_missing(data_dir):
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_text="abcd" * 5, completion_text="xy")
    row = _rows()[0]
    assert row["prompt_tokens"] == 20
    assert row["completion_tokens"] == 2
    assert row["tokens_estimated"] is True


def test_summarize_by_purpose(data_dir):
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=3, completion_tokens=1)
    llm_usage.record(purpose="resume_selection", model="m", attempts=1, outcome="ok",
                     prompt_tokens=7, completion_tokens=2)
    total = llm_usage.summarize(purpose="gap_fill")
    assert total["calls"] == 1 and total["prompt_tokens"] == 3
    assert llm_usage.summarize()["calls"] == 2


def test_write_failure_is_logged_not_raised(monkeypatch, caplog):
    secret = "postgresql://fluxcv:super-secret-pass@db.invalid:5432/fluxcv"

    def crash(row):
        raise RuntimeError(secret)

    monkeypatch.setattr(database, "insert_llm_usage", crash)
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=1, completion_tokens=1)
    assert _rows() == []
    assert any("usage" in r.getMessage().lower() for r in caplog.records)
    assert secret not in caplog.text and "super-secret-pass" not in caplog.text


# ---------------------------------------------------------------- task 2.6: extended fields

def test_legacy_record_keeps_old_fields_and_defaults_new_fields(data_dir):
    llm_usage.record(purpose="gap_fill", model="m1", attempts=2, outcome="ok",
                     prompt_tokens=10, completion_tokens=5)
    row = _rows()[0]
    assert (row["purpose"], row["model"], row["attempts"], row["outcome"]) == (
        "gap_fill", "m1", 2, "ok")
    assert (row["prompt_tokens"], row["completion_tokens"], row["tokens_estimated"]) == (
        10, 5, False)
    assert row["total_tokens"] == 15
    assert row["reasoning_tokens"] is None
    assert row["cached_tokens"] is None
    assert row["latency_ms"] is None
    assert row["provider"] is None
    assert row["outcome_reason"] is None
    assert row["cost"] is None
    assert row["currency"] is None


def test_record_total_tokens_defaults_to_sum_including_estimates(data_dir):
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_text="xyz")
    row = _rows()[0]
    assert row["prompt_tokens"] == 10 and row["completion_tokens"] == 3
    assert row["tokens_estimated"] is True
    assert row["total_tokens"] == 13

    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_tokens=5, total_tokens=99)
    assert _rows()[1]["total_tokens"] == 99


def test_record_accepts_extended_fields_and_preserves_explicit_cost(data_dir):
    llm_usage.record(
        purpose="gap_fill", model="m1", attempts=1, outcome="upstream_error",
        prompt_tokens=10, completion_tokens=5, total_tokens=20,
        reasoning_tokens=7, cached_tokens=4, latency_ms=123,
        provider="moonshot", outcome_reason="auth_failed",
        cost=0.123456, currency="CNY",
    )
    row = _rows()[0]
    assert (row["total_tokens"], row["reasoning_tokens"], row["cached_tokens"]) == (20, 7, 4)
    assert (row["latency_ms"], row["provider"], row["outcome_reason"]) == (
        123, "moonshot", "auth_failed")
    assert row["cost"] == 0.123456 and row["currency"] == "CNY"


def test_old_local_usage_file_is_not_read_and_summarize_shape_unchanged(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    old_line = {
        "time": "2026-12-16T00:00:00+00:00",
        "purpose": "gap_fill", "model": "old", "attempts": 1, "outcome": "ok",
        "prompt_tokens": 4, "completion_tokens": 2, "tokens_estimated": False,
    }
    local_file = data_dir / "llm_usage.jsonl"
    local_file.write_text(json.dumps(old_line) + "\n", encoding="utf-8")
    original = local_file.read_bytes()
    database.insert_llm_usage({
        "time": "2026-12-16T00:00:00+00:00",
        "purpose": "gap_fill", "model": "old", "attempts": 1, "outcome": "ok",
        "prompt_tokens": 4, "completion_tokens": 2, "tokens_estimated": False,
    })
    llm_usage.record(purpose="gap_fill", model="new", attempts=1, outcome="ok",
                     prompt_tokens=7, completion_tokens=3, provider="openai",
                     latency_ms=5)
    rows = _rows()
    assert len(rows) == 2
    assert rows[0]["model"] == "old" and rows[0]["tokens_estimated"] is False
    assert rows[1]["provider"] == "openai" and rows[1]["latency_ms"] == 5
    summary = llm_usage.summarize()
    assert summary == {"calls": 2, "prompt_tokens": 11, "completion_tokens": 5}
    assert set(summary) == {"calls", "prompt_tokens", "completion_tokens"}
    assert llm_usage.summarize(purpose="gap_fill") == summary
    assert local_file.read_bytes() == original


# ---------------------------------------------------------------- task 2.6: local pricing table

from pathlib import Path  # noqa: E402
import os  # noqa: E402

import app.config as app_config  # noqa: E402


def _write_pricing(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _pricing(entries):
    return {"moonshot": {"kimi-k2.6": entries}}


def test_pricing_file_from_env_setting_computes_cost_and_currency(data_dir, tmp_path, monkeypatch):
    pricing = _write_pricing(tmp_path / "prices.json", _pricing({
        "input_per_1m": 0.1, "output_per_1m": 0.3, "currency": "CNY",
    }))
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", str(pricing))
    llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                     prompt_tokens=123, completion_tokens=456, provider="moonshot")
    row = _rows()[0]
    assert row["cost"] == round((123 * 0.1 + 456 * 0.3) / 1_000_000, 6) == 0.000149
    assert row["currency"] == "CNY"


def test_pricing_defaults_to_env_path_parent(data_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", None)
    monkeypatch.setattr(app_config, "ENV_PATH", tmp_path / "config.env")
    _write_pricing(tmp_path / "llm-pricing.json", {
        "openai": {"gpt-4o-mini": {
            "input_per_1m": 2.0, "output_per_1m": 4.0, "currency": "USD",
        }},
    })
    llm_usage.record(purpose="gap_fill", model="gpt-4o-mini", attempts=1, outcome="ok",
                     prompt_tokens=100, completion_tokens=50, provider="openai")
    row = _rows()[0]
    assert row["cost"] == round((100 * 2.0 + 50 * 4.0) / 1_000_000, 6) == 0.0004
    assert row["currency"] == "USD"


@pytest.mark.parametrize("pricing", [
    None,
    "{bad json",
    [],
    {"moonshot": {"kimi-k2.6": {"input_per_1m": "abc", "output_per_1m": 1, "currency": "CNY"}}},
    {"moonshot": {"kimi-k2.6": {"input_per_1m": 1, "currency": "CNY"}}},
    {"moonshot": {"kimi-k2.6": {"input_per_1m": True, "output_per_1m": 1, "currency": "CNY"}}},
    {"moonshot": {"other-model": {"input_per_1m": 1, "output_per_1m": 1, "currency": "CNY"}}},
    {"openai": {"kimi-k2.6": {"input_per_1m": 1, "output_per_1m": 1, "currency": "CNY"}}},
])
def test_missing_invalid_or_unmatched_pricing_leaves_cost_null(
        data_dir, tmp_path, monkeypatch, pricing):
    path = tmp_path / "prices.json"
    if pricing is not None:
        _write_pricing(path, pricing)
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", str(path))
    llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_tokens=5, provider="moonshot")
    row = _rows()[0]
    assert row["cost"] is None and row["currency"] is None


def test_zero_rates_produce_zero_cost_with_currency(data_dir, tmp_path, monkeypatch):
    pricing = _write_pricing(tmp_path / "prices.json", _pricing({
        "input_per_1m": 0, "output_per_1m": 0, "currency": "CNY",
    }))
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", str(pricing))
    llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_tokens=5, provider="moonshot")
    row = _rows()[0]
    assert row["cost"] == 0.0 and row["currency"] == "CNY"


def test_pricing_table_is_cached_by_path_mtime_and_size(data_dir, tmp_path, monkeypatch):
    pricing = _write_pricing(tmp_path / "prices.json", _pricing({
        "input_per_1m": 1.0, "output_per_1m": 2.0, "currency": "CNY",
    }))
    monkeypatch.setattr(settings, "FLUXCV_PRICING_FILE", str(pricing))
    reads = []
    original = llm_usage._read_pricing_json

    def counting(path):
        reads.append(str(path))
        return original(path)

    monkeypatch.setattr(llm_usage, "_read_pricing_json", counting)
    for _ in range(2):
        llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                         prompt_tokens=10, completion_tokens=5, provider="moonshot")
    assert len(reads) == 1
    assert _rows()[-1]["cost"] == round((10 * 1.0 + 5 * 2.0) / 1_000_000, 6)

    # Same size, bumped mtime_ns -> reload.
    stat = pricing.stat()
    _write_pricing(pricing, _pricing({
        "input_per_1m": 3.0, "output_per_1m": 4.0, "currency": "CNY",
    }))
    os.utime(pricing, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000))
    llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_tokens=5, provider="moonshot")
    assert len(reads) == 2
    assert _rows()[-1]["cost"] == round((10 * 3.0 + 5 * 4.0) / 1_000_000, 6)

    # Different size -> reload again.
    _write_pricing(pricing, _pricing({
        "input_per_1m": 5.0, "output_per_1m": 6.0, "currency": "CNY",
        "note": "x" * 50,
    }))
    llm_usage.record(purpose="gap_fill", model="kimi-k2.6", attempts=1, outcome="ok",
                     prompt_tokens=10, completion_tokens=5, provider="moonshot")
    assert len(reads) == 3
    assert _rows()[-1]["cost"] == round((10 * 5.0 + 5 * 6.0) / 1_000_000, 6)


def test_usage_row_never_contains_prompts_answers_or_keys(data_dir):
    llm_usage.record(
        purpose="gap_fill", model="m", attempts=1, outcome="ok",
        prompt_text="PROMPT-SECRET-123", completion_text="ANSWER-SECRET-456",
        provider="openai",
    )
    serialized = json.dumps(_rows(), ensure_ascii=False, default=str)
    assert "PROMPT-SECRET-123" not in serialized
    assert "ANSWER-SECRET-456" not in serialized
    assert not (data_dir / "llm_usage.jsonl").exists()


def test_write_failure_with_extended_fields_does_not_raise_or_log_secrets(
        monkeypatch, caplog):
    secret_url = "postgresql://fluxcv:super-secret-pass@db.invalid:5432/fluxcv"

    def crash(row):
        raise RuntimeError(
            f"{secret_url} PROMPT-SECRET-123 ANSWER-SECRET-456"
        )

    monkeypatch.setattr(database, "insert_llm_usage", crash)
    llm_usage.record(
        purpose="gap_fill", model="m", attempts=1, outcome="ok",
        prompt_text="PROMPT-SECRET-123", completion_text="ANSWER-SECRET-456",
        provider="openai", latency_ms=12,
    )
    assert _rows() == []
    assert "PROMPT-SECRET-123" not in caplog.text
    assert "ANSWER-SECRET-456" not in caplog.text
    assert secret_url not in caplog.text and "super-secret-pass" not in caplog.text
    assert any("usage" in r.getMessage().lower() for r in caplog.records)
