import pytest

from app.services.llm_profiles import (
    MODEL_FIELD_MAX_COMPLETION_TOKENS,
    MODEL_FIELD_MAX_TOKENS,
    PROVIDER_AUTO,
    PROVIDER_CUSTOM,
    PROVIDER_DEEPSEEK,
    PROVIDER_ERROR,
    PROVIDER_MOONSHOT,
    PROVIDER_OLLAMA,
    PROVIDER_OPENAI,
    PROVIDER_VLLM,
    SUPPORTED_PROVIDERS,
    TEMPERATURE_ADJUSTABLE,
    TEMPERATURE_FIXED,
    TEMPERATURE_OMIT,
    ModelCapabilities,
    ProviderProfile,
    is_local_base_url,
    resolve_capabilities,
    resolve_profile,
    resolve_requires_api_key,
    validate_provider_value,
)


def test_supported_providers_and_constants():
    assert SUPPORTED_PROVIDERS == (
        PROVIDER_AUTO,
        PROVIDER_OPENAI,
        PROVIDER_MOONSHOT,
        PROVIDER_DEEPSEEK,
        PROVIDER_OLLAMA,
        PROVIDER_VLLM,
        PROVIDER_CUSTOM,
    )
    assert PROVIDER_ERROR == "服务提供商无效"
    assert MODEL_FIELD_MAX_TOKENS == "max_tokens"
    assert MODEL_FIELD_MAX_COMPLETION_TOKENS == "max_completion_tokens"


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, None),
        ("", None),
        ("   ", None),
        ("openai", PROVIDER_OPENAI),
        ("  Moonshot ", PROVIDER_MOONSHOT),
        ("AUTO", PROVIDER_AUTO),
    ],
)
def test_validate_provider_value_normalizes_blank_and_case(raw, expected):
    assert validate_provider_value(raw) == expected


def test_validate_provider_value_rejects_unknown_value():
    with pytest.raises(ValueError) as exc_info:
        validate_provider_value("unknown")

    assert str(exc_info.value) == PROVIDER_ERROR


def test_builtin_profiles_have_expected_defaults():
    openai = resolve_profile(PROVIDER_OPENAI, None)
    moonshot = resolve_profile(PROVIDER_MOONSHOT, None)
    deepseek = resolve_profile(PROVIDER_DEEPSEEK, None)
    ollama = resolve_profile(PROVIDER_OLLAMA, None)
    vllm = resolve_profile(PROVIDER_VLLM, None)
    custom = resolve_profile(PROVIDER_CUSTOM, None)

    assert openai.default_base_url == "https://api.openai.com/v1"
    assert moonshot.default_base_url == "https://api.moonshot.cn/v1"
    assert deepseek.default_base_url == "https://api.deepseek.com/v1"
    assert ollama.default_base_url == "http://localhost:11434/v1"
    assert vllm.default_base_url == "http://localhost:8000/v1"
    assert custom.default_base_url is None
    for profile in (openai, moonshot, deepseek, ollama, vllm, custom):
        assert isinstance(profile, ProviderProfile)
        assert profile.protocol == "openai_compatible"
        assert profile.api_key_placeholder == "not-needed"


@pytest.mark.parametrize(
    "base_url, expected_id",
    [
        ("https://api.openai.com/v1", PROVIDER_OPENAI),
        ("https://api.moonshot.cn/v1", PROVIDER_MOONSHOT),
        ("https://api.deepseek.com/v1", PROVIDER_DEEPSEEK),
        ("http://localhost:11434/v1", PROVIDER_OLLAMA),
        ("http://127.0.0.1:11434/v1", PROVIDER_OLLAMA),
        ("http://localhost:8000/v1", PROVIDER_VLLM),
        ("http://localhost:9999/v1", PROVIDER_CUSTOM),
        ("https://example.com/v1", PROVIDER_CUSTOM),
        ("", PROVIDER_CUSTOM),
        (None, PROVIDER_CUSTOM),
    ],
)
def test_auto_provider_is_detected_from_base_url(base_url, expected_id):
    assert resolve_profile(PROVIDER_AUTO, base_url).id == expected_id
    assert resolve_profile(None, base_url).id == expected_id
    assert resolve_profile("", base_url).id == expected_id


def test_explicit_provider_overrides_base_url_host():
    profile = resolve_profile(PROVIDER_VLLM, "https://api.openai.com/v1")

    assert profile.id == PROVIDER_VLLM
    assert profile.default_base_url == "http://localhost:8000/v1"


def test_resolve_profile_rejects_invalid_provider():
    with pytest.raises(ValueError) as exc_info:
        resolve_profile("bad", None)

    assert str(exc_info.value) == PROVIDER_ERROR


@pytest.mark.parametrize(
    "base_url, expected",
    [
        ("http://localhost:11434/v1", True),
        ("http://127.0.0.1:11434/v1", True),
        ("http://[::1]:11434/v1", True),
        ("https://api.openai.com/v1", False),
        ("http://localhost.evil.com/v1", False),
        ("", False),
        (None, False),
    ],
)
def test_is_local_base_url(base_url, expected):
    assert is_local_base_url(base_url) is expected


def test_api_key_requirement_by_provider_and_loopback():
    assert resolve_requires_api_key(resolve_profile(PROVIDER_OPENAI, None), "http://localhost:9999/v1") is True
    assert resolve_requires_api_key(resolve_profile(PROVIDER_MOONSHOT, None), "http://localhost:9999/v1") is True
    assert resolve_requires_api_key(resolve_profile(PROVIDER_DEEPSEEK, None), "http://localhost:9999/v1") is True

    assert resolve_requires_api_key(resolve_profile(PROVIDER_OLLAMA, None), "https://example.com/v1") is False
    assert resolve_requires_api_key(resolve_profile(PROVIDER_VLLM, None), "https://example.com/v1") is False

    assert resolve_requires_api_key(resolve_profile(PROVIDER_CUSTOM, None), "http://localhost:9999/v1") is False
    assert resolve_requires_api_key(resolve_profile(PROVIDER_CUSTOM, None), "http://127.0.0.1:8001/v1") is False
    assert resolve_requires_api_key(resolve_profile(PROVIDER_CUSTOM, None), "https://example.com/v1") is True


def test_default_capabilities_by_provider():
    openai_caps = resolve_capabilities(resolve_profile(PROVIDER_OPENAI, None), "gpt-4o-mini")
    assert openai_caps.temperature_policy == TEMPERATURE_ADJUSTABLE
    assert openai_caps.token_limit_field == MODEL_FIELD_MAX_TOKENS
    assert openai_caps.supports_json_object is True

    for provider in (PROVIDER_MOONSHOT, PROVIDER_DEEPSEEK, PROVIDER_OLLAMA, PROVIDER_VLLM, PROVIDER_CUSTOM):
        caps = resolve_capabilities(resolve_profile(provider, None), "some-model")
        assert caps.temperature_policy == TEMPERATURE_ADJUSTABLE
        assert caps.token_limit_field == MODEL_FIELD_MAX_TOKENS
        assert caps.supports_json_object is False


@pytest.mark.parametrize(
    "model",
    ["o1", "o1-mini", "o3", "o3-mini", "o4", "o4-mini", "gpt-5", "gpt-5-mini"],
)
def test_openai_reasoning_models_omit_temperature_and_use_max_completion_tokens(model):
    caps = resolve_capabilities(resolve_profile(PROVIDER_OPENAI, None), model)

    assert caps.temperature_policy == TEMPERATURE_OMIT
    assert caps.token_limit_field == MODEL_FIELD_MAX_COMPLETION_TOKENS


@pytest.mark.parametrize("model", ["gpt-4o", "gpt-4o-mini", "o2", "gpt-5x"])
def test_openai_non_reasoning_models_use_default_capabilities(model):
    caps = resolve_capabilities(resolve_profile(PROVIDER_OPENAI, None), model)

    assert caps.temperature_policy == TEMPERATURE_ADJUSTABLE
    assert caps.token_limit_field == MODEL_FIELD_MAX_TOKENS


@pytest.mark.parametrize(
    "provider, model, policy",
    [
        (PROVIDER_MOONSHOT, "kimi-k2.6", TEMPERATURE_OMIT),
        (PROVIDER_MOONSHOT, "moonshot-v1-8k", TEMPERATURE_ADJUSTABLE),
        (PROVIDER_DEEPSEEK, "deepseek-reasoner", TEMPERATURE_OMIT),
        (PROVIDER_DEEPSEEK, "deepseek-chat", TEMPERATURE_ADJUSTABLE),
        (PROVIDER_OLLAMA, "qwen2.5:7b", TEMPERATURE_ADJUSTABLE),
        (PROVIDER_VLLM, "Qwen/Qwen3-8B", TEMPERATURE_ADJUSTABLE),
    ],
)
def test_model_rules_override_only_matching_models(provider, model, policy):
    caps = resolve_capabilities(resolve_profile(provider, None), model)

    assert caps.temperature_policy == policy


def test_model_name_matching_is_case_insensitive_and_none_safe():
    caps = resolve_capabilities(resolve_profile(PROVIDER_MOONSHOT, None), "KIMI-K2.6")
    assert caps.temperature_policy == TEMPERATURE_OMIT

    caps_none = resolve_capabilities(resolve_profile(PROVIDER_OPENAI, None), None)
    assert caps_none.temperature_policy == TEMPERATURE_ADJUSTABLE


def test_fixed_temperature_policy_is_supported_by_capability_shape():
    caps = ModelCapabilities(
        temperature_policy=TEMPERATURE_FIXED,
        fixed_temperature=1.0,
        token_limit_field=MODEL_FIELD_MAX_TOKENS,
        supports_json_object=False,
    )

    assert caps.temperature_policy == "fixed"
    assert caps.fixed_temperature == 1.0
