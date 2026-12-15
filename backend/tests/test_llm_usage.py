"""Usage log: append-only JSONL under DATA_DIR, never failing the caller."""

import json

import pytest

from app.config import settings
from app.services import llm_usage


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setattr(settings, "DATA_DIR", d)
    return d


def _lines(data_dir):
    p = data_dir / "llm_usage.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]


def test_record_appends_one_json_line_with_fields(data_dir):
    llm_usage.record(purpose="gap_fill", model="m1", attempts=2, outcome="ok",
                     prompt_tokens=10, completion_tokens=5)
    llm_usage.record(purpose="gap_fill", model="m1", attempts=1, outcome="timeout")
    rows = _lines(data_dir)
    assert len(rows) == 2
    first = rows[0]
    assert set(first) >= {"time", "purpose", "model", "attempts", "outcome",
                          "prompt_tokens", "completion_tokens", "tokens_estimated"}
    assert first["prompt_tokens"] == 10 and first["tokens_estimated"] is False
    assert rows[1]["outcome"] == "timeout"


def test_directory_is_created_on_write(data_dir):
    assert not data_dir.exists()
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=1, completion_tokens=1)
    assert (data_dir / "llm_usage.jsonl").exists()


def test_estimate_when_usage_missing(data_dir):
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_text="abcd" * 5, completion_text="xy")
    row = _lines(data_dir)[0]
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


def test_write_failure_is_logged_not_raised(tmp_path, monkeypatch, caplog):
    blocker = tmp_path / "blocker"
    blocker.write_text("not a dir", encoding="utf-8")
    monkeypatch.setattr(settings, "DATA_DIR", blocker)  # cannot mkdir under a file
    llm_usage.record(purpose="gap_fill", model="m", attempts=1, outcome="ok",
                     prompt_tokens=1, completion_tokens=1)
    assert any("usage" in r.getMessage().lower() for r in caplog.records)
