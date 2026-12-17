"""厂商档案与模型能力解析（纯数据与纯函数，不读取运行时配置）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Dict, Optional, Tuple
from urllib.parse import urlsplit

PROVIDER_AUTO = "auto"
PROVIDER_OPENAI = "openai"
PROVIDER_MOONSHOT = "moonshot"
PROVIDER_DEEPSEEK = "deepseek"
PROVIDER_OLLAMA = "ollama"
PROVIDER_VLLM = "vllm"
PROVIDER_CUSTOM = "custom"

SUPPORTED_PROVIDERS: Tuple[str, ...] = (
    PROVIDER_AUTO,
    PROVIDER_OPENAI,
    PROVIDER_MOONSHOT,
    PROVIDER_DEEPSEEK,
    PROVIDER_OLLAMA,
    PROVIDER_VLLM,
    PROVIDER_CUSTOM,
)

PROVIDER_ERROR = "服务提供商无效"

TEMPERATURE_ADJUSTABLE = "adjustable"
TEMPERATURE_OMIT = "omit"
TEMPERATURE_FIXED = "fixed"

MODEL_FIELD_MAX_TOKENS = "max_tokens"
MODEL_FIELD_MAX_COMPLETION_TOKENS = "max_completion_tokens"

API_KEY_PLACEHOLDER = "not-needed"

_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


@dataclass(frozen=True)
class ModelCapabilities:
    temperature_policy: str = TEMPERATURE_ADJUSTABLE
    fixed_temperature: Optional[float] = None
    token_limit_field: str = MODEL_FIELD_MAX_TOKENS
    supports_json_object: bool = False


@dataclass(frozen=True)
class ModelRule:
    pattern: str
    temperature_policy: Optional[str] = None
    fixed_temperature: Optional[float] = None
    token_limit_field: Optional[str] = None
    supports_json_object: Optional[bool] = None


@dataclass(frozen=True)
class ProviderProfile:
    id: str
    label: str
    default_base_url: Optional[str]
    requires_api_key: bool
    allows_keyless_local: bool = False
    api_key_placeholder: str = API_KEY_PLACEHOLDER
    protocol: str = "openai_compatible"
    hosts: Tuple[str, ...] = ()
    capabilities: ModelCapabilities = field(default_factory=ModelCapabilities)
    model_rules: Tuple[ModelRule, ...] = ()


PROFILES: Dict[str, ProviderProfile] = {
    PROVIDER_OPENAI: ProviderProfile(
        id=PROVIDER_OPENAI,
        label="OpenAI",
        default_base_url="https://api.openai.com/v1",
        requires_api_key=True,
        hosts=("api.openai.com",),
        capabilities=ModelCapabilities(supports_json_object=True),
        model_rules=(
            ModelRule(
                pattern=r"^(o[134](?:$|-)|gpt-5(?:$|-))",
                temperature_policy=TEMPERATURE_OMIT,
                token_limit_field=MODEL_FIELD_MAX_COMPLETION_TOKENS,
            ),
        ),
    ),
    PROVIDER_MOONSHOT: ProviderProfile(
        id=PROVIDER_MOONSHOT,
        label="Moonshot (Kimi)",
        default_base_url="https://api.moonshot.cn/v1",
        requires_api_key=True,
        hosts=("api.moonshot.cn",),
        model_rules=(
            ModelRule(pattern=r"^kimi-k2\.6", temperature_policy=TEMPERATURE_OMIT),
        ),
    ),
    PROVIDER_DEEPSEEK: ProviderProfile(
        id=PROVIDER_DEEPSEEK,
        label="DeepSeek",
        default_base_url="https://api.deepseek.com/v1",
        requires_api_key=True,
        hosts=("api.deepseek.com",),
        model_rules=(
            ModelRule(pattern=r"^deepseek-reasoner", temperature_policy=TEMPERATURE_OMIT),
        ),
    ),
    PROVIDER_OLLAMA: ProviderProfile(
        id=PROVIDER_OLLAMA,
        label="Ollama",
        default_base_url="http://localhost:11434/v1",
        requires_api_key=False,
        allows_keyless_local=True,
    ),
    PROVIDER_VLLM: ProviderProfile(
        id=PROVIDER_VLLM,
        label="vLLM",
        default_base_url="http://localhost:8000/v1",
        requires_api_key=False,
        allows_keyless_local=True,
    ),
    PROVIDER_CUSTOM: ProviderProfile(
        id=PROVIDER_CUSTOM,
        label="自定义 OpenAI 兼容",
        default_base_url=None,
        requires_api_key=True,
        allows_keyless_local=True,
    ),
}


def validate_provider_value(value: Optional[str]) -> Optional[str]:
    """规范化 provider 配置值；空白视为未设置，非法值抛出固定错误。"""
    if value is None:
        return None
    normalized = str(value).strip().lower()
    if not normalized:
        return None
    if normalized not in SUPPORTED_PROVIDERS:
        raise ValueError(PROVIDER_ERROR)
    return normalized


def _parse_url(base_url: Optional[str]):
    if not base_url:
        return None, None
    try:
        parsed = urlsplit(str(base_url).strip())
        host = parsed.hostname.lower() if parsed.hostname else ""
        port = parsed.port
    except ValueError:
        return "", None
    return host, port


def is_local_base_url(base_url: Optional[str]) -> bool:
    host, _ = _parse_url(base_url)
    return bool(host) and host in _LOOPBACK_HOSTS


def _detect_profile(base_url: Optional[str]) -> ProviderProfile:
    host, port = _parse_url(base_url)
    host = host or ""
    for profile_id in (PROVIDER_OPENAI, PROVIDER_MOONSHOT, PROVIDER_DEEPSEEK):
        if host in PROFILES[profile_id].hosts:
            return PROFILES[profile_id]
    if host in _LOOPBACK_HOSTS:
        if port == 11434:
            return PROFILES[PROVIDER_OLLAMA]
        if port == 8000:
            return PROFILES[PROVIDER_VLLM]
        return PROFILES[PROVIDER_CUSTOM]
    return PROFILES[PROVIDER_CUSTOM]


def resolve_profile(provider: Optional[str], base_url: Optional[str]) -> ProviderProfile:
    normalized = validate_provider_value(provider)
    if normalized is None or normalized == PROVIDER_AUTO:
        return _detect_profile(base_url)
    return PROFILES[normalized]


def resolve_requires_api_key(profile: ProviderProfile, base_url: Optional[str]) -> bool:
    if not profile.requires_api_key:
        return False
    if profile.allows_keyless_local and is_local_base_url(base_url):
        return False
    return True


def resolve_capabilities(
    profile: ProviderProfile, model: Optional[str]
) -> ModelCapabilities:
    capabilities = profile.capabilities
    if not model:
        return capabilities
    for rule in profile.model_rules:
        if not re.search(rule.pattern, str(model), re.IGNORECASE):
            continue
        updates = {}
        if rule.temperature_policy is not None:
            updates["temperature_policy"] = rule.temperature_policy
        if rule.fixed_temperature is not None:
            updates["fixed_temperature"] = rule.fixed_temperature
        if rule.token_limit_field is not None:
            updates["token_limit_field"] = rule.token_limit_field
        if rule.supports_json_object is not None:
            updates["supports_json_object"] = rule.supports_json_object
        return replace(capabilities, **updates)
    return capabilities
