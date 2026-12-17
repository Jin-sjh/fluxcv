"""Request models for model configuration: fixed validation messages, no key echo."""

import pytest
from pydantic import ValidationError

from app.models.model_config import ModelConfigRequest, TestConnectionRequest


def _errors(exc: ValidationError):
    return [e["msg"] for e in exc.value.errors()]


def test_save_request_normalizes_key_and_accepts_base_url():
    req = ModelConfigRequest(
        default_model="gpt-4o-mini",
        instructor_model="gpt-4o",
        api_key="  secret-key  ",
        base_url="https://api.example.com/v1",
    )
    assert req.api_key == "secret-key"
    assert req.base_url == "https://api.example.com/v1"


@pytest.mark.parametrize("blank", ["", "   ", None])
def test_save_request_blank_key_is_treated_as_omitted(blank):
    req = ModelConfigRequest(default_model="gpt-4o-mini", api_key=blank)
    assert req.api_key is None


@pytest.mark.parametrize("bad_key", [
    "line1\nline2",
    "line1\rline2",
    "has space inside",
    "tab\tinside",
    "ctrl\x01char",
    "x" * 4097,
])
def test_save_request_rejects_invalid_key_without_echo(bad_key):
    with pytest.raises(ValidationError) as exc:
        ModelConfigRequest(default_model="gpt-4o-mini", api_key=bad_key)
    assert "API 密钥格式无效" in _errors(exc)
    assert bad_key not in " ".join(_errors(exc))


@pytest.mark.parametrize("good_url", [
    "https://api.openai.com/v1",
    "http://localhost:8000/v1",
    "https://example.com/v1/chat",
])
def test_save_request_accepts_http_and_https_base_url(good_url):
    req = ModelConfigRequest(default_model="gpt-4o-mini", base_url=good_url)
    assert req.base_url == good_url


@pytest.mark.parametrize("bad_url", [
    "",
    "   ",
    "https://example.com/v1\nFLUXCV_API_KEY=x",
    "ftp://example.com/v1",
    "example.com/v1",
    "https:///v1",
    "https://user:pass@example.com/v1",
    "https://example.com/v1 bad",
    "https://example.com/" + "a" * 2049,
])
def test_save_request_rejects_invalid_base_url(bad_url):
    with pytest.raises(ValidationError) as exc:
        ModelConfigRequest(default_model="gpt-4o-mini", base_url=bad_url)
    assert "API 端点格式无效" in _errors(exc)


@pytest.mark.parametrize("bad_model", ["", "bad model", "gpt-4o\nX=1", "x" * 101])
def test_save_request_rejects_invalid_model_names(bad_model):
    with pytest.raises(ValidationError) as exc:
        ModelConfigRequest(default_model=bad_model)
    assert "模型名称格式无效" in _errors(exc)


def test_save_request_requires_default_model():
    with pytest.raises(ValidationError) as exc:
        ModelConfigRequest()
    assert "模型名称格式无效" in _errors(exc)


@pytest.mark.parametrize("provider", [
    "auto", "openai", "moonshot", "deepseek", "ollama", "vllm", "custom",
])
def test_save_request_accepts_supported_providers(provider):
    req = ModelConfigRequest(default_model="gpt-4o-mini", provider=provider)
    assert req.provider == provider


@pytest.mark.parametrize("provider", [None, "", "   "])
def test_save_request_blank_provider_is_treated_as_omitted(provider):
    req = ModelConfigRequest(default_model="gpt-4o-mini", provider=provider)
    assert req.provider is None


def test_save_request_normalizes_provider_case_and_whitespace():
    req = ModelConfigRequest(default_model="gpt-4o-mini", provider="  DeepSeek  ")
    assert req.provider == "deepseek"


@pytest.mark.parametrize("bad_provider", [
    "anthropic",
    "openai2",
    "not a provider",
    "bogus-provider-secret-value",
])
def test_save_request_rejects_invalid_provider_without_echo(bad_provider):
    with pytest.raises(ValidationError) as exc:
        ModelConfigRequest(default_model="gpt-4o-mini", provider=bad_provider)
    assert "服务提供商无效" in _errors(exc)
    assert bad_provider not in " ".join(_errors(exc))


def test_test_connection_request_fields_optional_and_blank_key_falls_back():
    req = TestConnectionRequest()
    assert (req.api_key, req.base_url, req.model) == (None, None, None)
    req = TestConnectionRequest(api_key="   ", base_url="https://x.example/v1", model="m-1")
    assert req.api_key is None
    assert req.base_url == "https://x.example/v1"
    assert req.model == "m-1"


@pytest.mark.parametrize("payload", [
    {"model": ""},
    {"model": "bad model"},
    {"base_url": ""},
    {"base_url": "ftp://x.example/v1"},
    {"api_key": "a\nb"},
])
def test_test_connection_request_rejects_explicit_invalid_values(payload):
    with pytest.raises(ValidationError):
        TestConnectionRequest(**payload)


def test_test_connection_request_blank_base_or_model_not_treated_as_fallback():
    with pytest.raises(ValidationError):
        TestConnectionRequest(base_url="   ")
    with pytest.raises(ValidationError):
        TestConnectionRequest(model="")
