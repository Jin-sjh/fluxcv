"""Request models for model configuration.

All field validation lives here. The route maps validation errors to fixed
messages and never echoes submitted values.
"""

import re
from typing import Any, Optional
from urllib.parse import urlsplit

from pydantic import BaseModel, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.services.llm_profiles import PROVIDER_ERROR, validate_provider_value

MODEL_NAME_PATTERN = r"^[A-Za-z0-9._:/\-]{1,100}$"
_MODEL_NAME_RE = re.compile(MODEL_NAME_PATTERN)

MODEL_NAME_ERROR = "模型名称格式无效"
API_KEY_ERROR = "API 密钥格式无效"
BASE_URL_ERROR = "API 端点格式无效"


def _check_model_name(value: Any) -> str:
    if not isinstance(value, str) or not _MODEL_NAME_RE.fullmatch(value):
        raise PydanticCustomError("invalid_format", MODEL_NAME_ERROR)
    return value


def _check_optional_model_name(value: Any) -> Optional[str]:
    if value is None:
        return None
    return _check_model_name(value)


def _check_api_key(value: Any) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PydanticCustomError("invalid_format", API_KEY_ERROR)
    if len(value) > 4096:
        raise PydanticCustomError("invalid_format", API_KEY_ERROR)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise PydanticCustomError("invalid_format", API_KEY_ERROR)
    trimmed = value.strip()
    if not trimmed:
        return None
    if any(ch.isspace() for ch in trimmed):
        raise PydanticCustomError("invalid_format", API_KEY_ERROR)
    return trimmed


def _check_provider(value: Any) -> Optional[str]:
    try:
        return validate_provider_value(value)
    except (ValueError, TypeError) as exc:
        raise PydanticCustomError("invalid_format", PROVIDER_ERROR) from exc


def _check_base_url(value: Any) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise PydanticCustomError("invalid_format", BASE_URL_ERROR)
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise PydanticCustomError("invalid_format", BASE_URL_ERROR)
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise PydanticCustomError("invalid_format", BASE_URL_ERROR) from exc
    if (parsed.scheme.lower() not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None):
        raise PydanticCustomError("invalid_format", BASE_URL_ERROR)
    return value


class ModelConfigRequest(BaseModel):
    default_model: str
    instructor_model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    provider: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _require_default_model(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get("default_model") is None:
            raise PydanticCustomError("invalid_format", MODEL_NAME_ERROR)
        return data

    @field_validator("default_model", mode="before")
    @classmethod
    def _validate_default_model(cls, value: Any) -> str:
        return _check_model_name(value)

    @field_validator("instructor_model", mode="before")
    @classmethod
    def _validate_instructor_model(cls, value: Any) -> Optional[str]:
        return _check_optional_model_name(value)

    @field_validator("api_key", mode="before")
    @classmethod
    def _validate_api_key(cls, value: Any) -> Optional[str]:
        return _check_api_key(value)

    @field_validator("base_url", mode="before")
    @classmethod
    def _validate_base_url(cls, value: Any) -> Optional[str]:
        return _check_base_url(value)

    @field_validator("provider", mode="before")
    @classmethod
    def _validate_provider(cls, value: Any) -> Optional[str]:
        return _check_provider(value)


class TestConnectionRequest(BaseModel):
    __test__ = False

    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    provider: Optional[str] = None
    instructor_model: Optional[str] = None

    @field_validator("api_key", mode="before")
    @classmethod
    def _validate_api_key(cls, value: Any) -> Optional[str]:
        return _check_api_key(value)

    @field_validator("base_url", mode="before")
    @classmethod
    def _validate_base_url(cls, value: Any) -> Optional[str]:
        return _check_base_url(value)

    @field_validator("model", mode="before")
    @classmethod
    def _validate_model(cls, value: Any) -> Optional[str]:
        return _check_optional_model_name(value)

    @field_validator("provider", mode="before")
    @classmethod
    def _validate_provider(cls, value: Any) -> Optional[str]:
        return _check_provider(value)

    @field_validator("instructor_model", mode="before")
    @classmethod
    def _validate_instructor_model(cls, value: Any) -> Optional[str]:
        return _check_optional_model_name(value)
