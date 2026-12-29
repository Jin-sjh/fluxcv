"""
Application Configuration Module
Centralized configuration management with environment variables
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import Field, TypeAdapter, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import dotenv_values, load_dotenv

from app.utils import get_logger

logger = get_logger("app.config")

ENV_PATH = Path(os.environ.get("FLUXCV_ENV_FILE") or (Path(__file__).parent.parent / ".env"))

# Environment variables that were already set by the process at startup win over .env.
_PROCESS_ENV_KEYS = set(os.environ)


def _read_env_file(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    try:
        values = dotenv_values(str(path), encoding="utf-8")
    except OSError:
        return {}
    return {key: (value if value is not None else "") for key, value in values.items()}


def _file_signature(path: Path) -> Tuple[str, Optional[int], Optional[int]]:
    try:
        stat = path.stat()
    except OSError:
        return (str(path), None, None)
    return (str(path), stat.st_mtime_ns, stat.st_size)


_ENV_SNAPSHOT = _read_env_file(ENV_PATH)
_ENV_SIGNATURE = _file_signature(ENV_PATH)

# .env only fills keys missing from the process environment (process env wins).
load_dotenv(ENV_PATH, override=False)


class Settings(BaseSettings):
    """Application settings with environment variable support"""

    APP_NAME: str = "fluxCV API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, alias="DEBUG")

    FLUXCV_API_KEY: Optional[str] = Field(default=None, alias="FLUXCV_API_KEY")
    FLUXCV_BASE_URL: str = Field(
        default="https://api.openai.com/v1",
        alias="FLUXCV_BASE_URL"
    )
    FLUXCV_PROVIDER: str = Field(default="auto", alias="FLUXCV_PROVIDER")
    FLUXCV_PRICING_FILE: Optional[str] = Field(default=None, alias="FLUXCV_PRICING_FILE")
    DEFAULT_MODEL: str = Field(default="gpt-4o-mini", alias="DEFAULT_MODEL")
    INSTRUCTOR_MODEL: str = Field(default="gpt-4o-mini", alias="INSTRUCTOR_MODEL")

    # PostgreSQL connection string (required at runtime; never logged).
    FLUXCV_DATABASE_URL: Optional[str] = Field(default=None, alias="FLUXCV_DATABASE_URL")
    # Seed tracked demo JSON from DATA_DIR at startup (off by default).
    FLUXCV_SEED_DEMO_DATA: bool = Field(default=False, alias="FLUXCV_SEED_DEMO_DATA")

    # Initial credits issued when a normal account's wallet is first opened.
    # Integer 0..1,000,000; invalid values fail startup, invalid .env hot updates
    # are ignored with a warning (previous value kept).
    FLUXCV_SIGNUP_CREDITS: int = Field(
        default=100,
        ge=0,
        le=1_000_000,
        alias="FLUXCV_SIGNUP_CREDITS",
    )

    # Admin token for every /api route except the open list (see app/security.py).
    # Empty or whitespace-only means unset: protected routes then return 503.
    FLUXCV_ADMIN_TOKEN: Optional[str] = Field(default=None, alias="FLUXCV_ADMIN_TOKEN")

    # Login session (JWT) settings (see app/security.py). A blank or whitespace
    # -only secret counts as unset: auth endpoints then return 503 AUTH_NOT_CONFIGURED.
    FLUXCV_JWT_SECRET: Optional[str] = Field(default=None, alias="FLUXCV_JWT_SECRET")
    FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS: int = Field(default=7, alias="FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS")

    # Auth rate limiting (in-process sliding window, single worker before PostgreSQL).
    # All thresholds are positive integers; invalid values fail at startup.
    FLUXCV_LOGIN_MAX_FAILURES: int = Field(default=5, gt=0, alias="FLUXCV_LOGIN_MAX_FAILURES")
    FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS: int = Field(default=900, gt=0, alias="FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS")
    FLUXCV_LOGIN_LOCKOUT_SECONDS: int = Field(default=900, gt=0, alias="FLUXCV_LOGIN_LOCKOUT_SECONDS")
    FLUXCV_REGISTER_MAX_ATTEMPTS: int = Field(default=10, gt=0, alias="FLUXCV_REGISTER_MAX_ATTEMPTS")
    FLUXCV_REGISTER_WINDOW_SECONDS: int = Field(default=600, gt=0, alias="FLUXCV_REGISTER_WINDOW_SECONDS")

    # Demo account (username `demo`, data key `user_demo_showcase`). Created on
    # startup only when FLUXCV_DEMO_ACCOUNT_ENABLED is true AND the password is
    # non-blank; login re-checks the runtime switch.
    FLUXCV_DEMO_ACCOUNT_ENABLED: bool = Field(default=False, alias="FLUXCV_DEMO_ACCOUNT_ENABLED")
    FLUXCV_DEMO_ACCOUNT_PASSWORD: Optional[str] = Field(default=None, alias="FLUXCV_DEMO_ACCOUNT_PASSWORD")

    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:3001,http://localhost:3002,http://localhost:3003,http://localhost:3004,http://localhost:3005,http://127.0.0.1:3000",
        alias="CORS_ORIGINS"
    )

    BACKEND_URL: str = Field(
        default="http://localhost:8000",
        alias="BACKEND_URL"
    )

    DATA_DIR: Path = Field(
        default_factory=lambda: Path(__file__).parent.parent / "data"
    )

    LOG_LEVEL: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    @property
    def has_api_key(self) -> bool:
        """Check if API key is configured"""
        return bool(self.FLUXCV_API_KEY)

    @property
    def fluxcv_database_url(self) -> Optional[str]:
        """PostgreSQL connection string trimmed; blank/whitespace-only means unset"""
        value = (self.FLUXCV_DATABASE_URL or "").strip()
        return value or None

    @property
    def fluxcv_jwt_secret(self) -> Optional[str]:
        """JWT secret trimmed; blank/whitespace-only counts as unset"""
        value = (self.FLUXCV_JWT_SECRET or "").strip()
        return value or None

    @property
    def fluxcv_demo_account_password(self) -> Optional[str]:
        """Demo account password trimmed; blank counts as unset"""
        value = (self.FLUXCV_DEMO_ACCOUNT_PASSWORD or "").strip()
        return value or None

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="",
    )


settings = Settings()


def get_settings() -> Settings:
    """Get application settings instance"""
    return settings


def _settings_field_map() -> Dict[str, Tuple[str, Any]]:
    fields: Dict[str, Tuple[str, Any]] = {}
    for name, info in Settings.model_fields.items():
        alias = info.alias or name
        fields[alias] = (name, info)
        fields[name] = (name, info)
    return fields


def _field_default(info: Any) -> Any:
    if info.default_factory is not None:
        return info.default_factory()
    return info.default


_SIGNUP_CREDITS_PATTERN = re.compile(r"^[+-]?[0-9]+$")


def _parse_signup_credits(value: str) -> Optional[int]:
    """Parse FLUXCV_SIGNUP_CREDITS text strictly and enforce 0..1,000,000."""
    text = value.strip()
    if not _SIGNUP_CREDITS_PATTERN.fullmatch(text):
        return None
    parsed = int(text)
    if not 0 <= parsed <= 1_000_000:
        return None
    return parsed


def _apply_env_change(key: str, value: Optional[str],
                      fields: Dict[str, Tuple[str, Any]]) -> bool:
    """Apply one .env key (None means deleted) unless the process env owns it."""
    if key in _PROCESS_ENV_KEYS:
        return False

    field = fields.get(key)
    changed = False
    if value is not None:
        if key == "FLUXCV_PROVIDER":
            from app.services.llm_profiles import validate_provider_value

            try:
                normalized = validate_provider_value(value)
            except ValueError:
                logger.warning("忽略 .env 中非法的 FLUXCV_PROVIDER 配置")
                return False
            value = normalized or "auto"
        if key == "FLUXCV_SIGNUP_CREDITS":
            parsed = _parse_signup_credits(value)
            if parsed is None:
                logger.warning("忽略 .env 中无效的 FLUXCV_SIGNUP_CREDITS 配置")
                return False
            if getattr(settings, "FLUXCV_SIGNUP_CREDITS") != parsed or os.environ.get(key) != value:
                setattr(settings, "FLUXCV_SIGNUP_CREDITS", parsed)
                os.environ[key] = value
                return True
            return False
        if field is not None:
            name, info = field
            try:
                coerced = TypeAdapter(info.annotation).validate_python(value)
            except ValidationError:
                logger.warning("忽略 .env 中无效的 %s 配置", key)
                return False
            if getattr(settings, name) != coerced or os.environ.get(key) != value:
                setattr(settings, name, coerced)
                os.environ[key] = value
                changed = True
        elif os.environ.get(key) != value:
            os.environ[key] = value
            changed = True
        return changed

    if key in os.environ:
        os.environ.pop(key, None)
        changed = True
    if field is not None:
        name, info = field
        default = _field_default(info)
        if getattr(settings, name) != default:
            setattr(settings, name, default)
            changed = True
    return changed


def refresh_settings_from_env_file() -> bool:
    """Apply changes made to the .env file by another process to this process.

    Keys already provided by the process environment are never overwritten or
    removed. Keys deleted from the file are removed from ``os.environ`` and
    restored to their field default. An invalid runtime ``FLUXCV_PROVIDER`` is
    ignored with a warning (the previous value stays). When ``ENV_PATH`` itself
    changes, only the baseline signature/snapshot is refreshed.
    """
    global _ENV_SIGNATURE, _ENV_SNAPSHOT
    path = ENV_PATH
    signature = _file_signature(path)
    if _ENV_SIGNATURE is None or _ENV_SIGNATURE[0] != signature[0]:
        _ENV_SNAPSHOT = _read_env_file(path)
        _ENV_SIGNATURE = signature
        return False
    if signature == _ENV_SIGNATURE:
        return False

    old_values = _ENV_SNAPSHOT
    new_values = _read_env_file(path)
    fields = _settings_field_map()
    changed = False
    for key in sorted(set(old_values) | set(new_values)):
        if key in new_values:
            if old_values.get(key) == new_values[key]:
                continue
            if _apply_env_change(key, new_values[key], fields):
                changed = True
        elif _apply_env_change(key, None, fields):
            changed = True
    _ENV_SNAPSHOT = new_values
    _ENV_SIGNATURE = signature
    return changed
