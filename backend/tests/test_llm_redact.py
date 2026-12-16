"""Redaction of secrets from anything the LLM gateway logs."""

from app.config import settings
from app.services.llm_redact import redact


def test_configured_key_is_replaced(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "supersecretvalue123")
    assert redact("upstream said supersecretvalue123 is bad") == "upstream said *** is bad"


def test_bearer_and_sk_tokens_are_replaced(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    out = redact("Authorization: Bearer abc.def-123 and key sk-abcdef123456")
    assert "abc.def-123" not in out
    assert "sk-abcdef123456" not in out
    assert out.count("***") == 2


def test_plain_text_unchanged(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    assert redact("timeout after 45 seconds") == "timeout after 45 seconds"


def test_reads_key_at_call_time(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "first-key-value")
    assert "first-key-value" not in redact("first-key-value")
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "second-key-value")
    assert redact("first-key-value") == "first-key-value"


def test_extra_secrets_are_replaced_without_sk_shape(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", None)
    out = redact("auth failed for plain-temp-secret-123", extra_secrets=("plain-temp-secret-123",))
    assert out == "auth failed for ***"


def test_extra_secrets_and_configured_key_both_replaced(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "saved-secret-value")
    out = redact("saved-secret-value and other-temp-secret and Bearer tok.123",
                 extra_secrets=("other-temp-secret", ""))
    assert "saved-secret-value" not in out
    assert "other-temp-secret" not in out
    assert "tok.123" not in out
    assert out.count("***") == 3
