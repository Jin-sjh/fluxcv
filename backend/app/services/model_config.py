"""Model configuration persistence: atomic .env writes and runtime sync."""

import os
import re
import tempfile
from pathlib import Path
from typing import Optional

import app.config as app_config
from app.config import settings
from app.services import llm_service
from app.services.llm_profiles import validate_provider_value

_COMMENT_KEY_LINE = re.compile(r"^(\s*#\s*FLUXCV_API_KEY\s*=).*$")


def _active_key(line: str) -> Optional[str]:
    if line.lstrip().startswith("#") or "=" not in line:
        return None
    return line.split("=", 1)[0].strip()


def _newline_for(content: str) -> str:
    return "\r\n" if "\r\n" in content else "\n"


def _render(lines: list, newline: str) -> str:
    if not lines:
        return ""
    return newline.join(lines) + newline


def _read_lines(path: Path) -> tuple:
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    return content.splitlines(), _newline_for(content)


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".env.", dir=str(path.parent))
    tmp_path = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def _sync_baseline(path: Path) -> None:
    app_config._ENV_SNAPSHOT = app_config._read_env_file(path)
    app_config._ENV_SIGNATURE = app_config._file_signature(path)


def _apply_updates(lines: list, updates: dict) -> list:
    updated = []
    seen = set()
    for line in lines:
        key = _active_key(line)
        if key in updates:
            prefix = line.split("=", 1)[0]
            updated.append(f"{prefix}={updates[key]}")
            seen.add(key)
        else:
            updated.append(line)
    for key, value in updates.items():
        if key not in seen:
            updated.append(f"{key}={value}")
    return updated


def save_config(
    *,
    default_model: str,
    instructor_model: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    provider: Optional[str] = None,
) -> None:
    normalized_provider = validate_provider_value(provider) if provider is not None else None
    updates = {"DEFAULT_MODEL": default_model}
    if instructor_model is not None:
        updates["INSTRUCTOR_MODEL"] = instructor_model
    if api_key is not None:
        updates["FLUXCV_API_KEY"] = api_key
    if base_url is not None:
        updates["FLUXCV_BASE_URL"] = base_url
    if normalized_provider is not None:
        updates["FLUXCV_PROVIDER"] = normalized_provider

    path = app_config.ENV_PATH
    lines, newline = _read_lines(path)
    _write_atomic(path, _render(_apply_updates(lines, updates), newline))

    os.environ["DEFAULT_MODEL"] = default_model
    settings.DEFAULT_MODEL = default_model
    settings.INSTRUCTOR_MODEL = instructor_model or default_model
    if instructor_model is not None:
        os.environ["INSTRUCTOR_MODEL"] = instructor_model
    if api_key is not None:
        os.environ["FLUXCV_API_KEY"] = api_key
        settings.FLUXCV_API_KEY = api_key
    if base_url is not None:
        os.environ["FLUXCV_BASE_URL"] = base_url
        settings.FLUXCV_BASE_URL = base_url
    if normalized_provider is not None:
        os.environ["FLUXCV_PROVIDER"] = normalized_provider
        settings.FLUXCV_PROVIDER = normalized_provider
    _sync_baseline(path)
    llm_service.reset_clients()


def clear_api_key() -> None:
    path = app_config.ENV_PATH
    lines, newline = _read_lines(path)
    updated = []
    seen_active = False
    for line in lines:
        if _COMMENT_KEY_LINE.match(line):
            updated.append(_COMMENT_KEY_LINE.match(line).group(1))
        elif _active_key(line) == "FLUXCV_API_KEY":
            updated.append(line.split("=", 1)[0] + "=")
            seen_active = True
        else:
            updated.append(line)
    if not seen_active:
        updated.append("FLUXCV_API_KEY=")
    _write_atomic(path, _render(updated, newline))

    settings.FLUXCV_API_KEY = None
    os.environ.pop("FLUXCV_API_KEY", None)
    _sync_baseline(path)
    llm_service.reset_clients()
