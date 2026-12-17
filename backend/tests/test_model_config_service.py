"""Model config persistence: atomic .env writes, runtime sync and key clearing."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import app.config as app_config
from app.config import settings
from app.services import llm_service, model_config

OLD_KEY = "old-secret-778899"
NEW_KEY = "new-secret-112233"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / "backend" / ".env"
    path.parent.mkdir()
    path.write_text(
        "# comment line\n"
        f"FLUXCV_API_KEY={OLD_KEY}\n"
        "FLUXCV_BASE_URL=https://old.example/v1\n"
        "DEFAULT_MODEL=old-default\n"
        "INSTRUCTOR_MODEL=old-instructor\n"
        "FLUXCV_PROVIDER=deepseek\n"
        "OTHER=keep-me\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", OLD_KEY)
    monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://old.example/v1")
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "old-default")
    monkeypatch.setattr(settings, "INSTRUCTOR_MODEL", "old-instructor")
    monkeypatch.setattr(settings, "FLUXCV_PROVIDER", "deepseek")
    monkeypatch.setenv("FLUXCV_API_KEY", OLD_KEY)
    monkeypatch.setenv("FLUXCV_BASE_URL", "https://old.example/v1")
    monkeypatch.setenv("FLUXCV_PROVIDER", "deepseek")
    reset_calls = []
    monkeypatch.setattr(llm_service, "reset_clients", lambda: reset_calls.append(True))
    return path, reset_calls


def test_env_file_is_read_at_import(tmp_path):
    custom = tmp_path / "custom.env"
    custom.write_text("DEFAULT_MODEL=from-custom-file\n", encoding="utf-8")
    env = dict(os.environ)
    for key in ("DEFAULT_MODEL", "FLUXCV_API_KEY", "FLUXCV_BASE_URL", "FLUXCV_PROVIDER"):
        env.pop(key, None)
    env["FLUXCV_ENV_FILE"] = str(custom)
    backend = Path(__file__).resolve().parent.parent
    out = subprocess.run(
        [sys.executable, "-c", "import app.config as c; print(c.ENV_PATH); print(c.settings.DEFAULT_MODEL)"],
        cwd=backend, env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    assert Path(out[0]).resolve() == custom.resolve()
    assert out[1] == "from-custom-file"


def test_save_config_writes_key_and_base_url_and_applies_runtime(env_file):
    path, reset_calls = env_file
    model_config.save_config(
        default_model="new-default",
        instructor_model="new-instructor",
        api_key=NEW_KEY,
        base_url="https://new.example/v1",
    )
    text = path.read_text(encoding="utf-8")
    assert f"FLUXCV_API_KEY={NEW_KEY}" in text
    assert "FLUXCV_BASE_URL=https://new.example/v1" in text
    assert "DEFAULT_MODEL=new-default" in text
    assert "INSTRUCTOR_MODEL=new-instructor" in text
    assert "# comment line" in text and "OTHER=keep-me" in text
    assert settings.FLUXCV_API_KEY == NEW_KEY
    assert settings.FLUXCV_BASE_URL == "https://new.example/v1"
    assert settings.DEFAULT_MODEL == "new-default"
    assert settings.INSTRUCTOR_MODEL == "new-instructor"
    assert os.environ["FLUXCV_API_KEY"] == NEW_KEY
    assert os.environ["FLUXCV_BASE_URL"] == "https://new.example/v1"
    assert reset_calls == [True]


def test_save_config_writes_provider_and_syncs_baseline(env_file):
    path, reset_calls = env_file
    model_config.save_config(default_model="new-default", provider="  Ollama ")
    text = path.read_text(encoding="utf-8")
    assert "FLUXCV_PROVIDER=ollama" in text
    assert settings.FLUXCV_PROVIDER == "ollama"
    assert os.environ["FLUXCV_PROVIDER"] == "ollama"
    assert app_config._ENV_SIGNATURE == app_config._file_signature(path)
    assert app_config._ENV_SNAPSHOT.get("FLUXCV_PROVIDER") == "ollama"
    assert app_config.refresh_settings_from_env_file() is False
    assert reset_calls == [True]


@pytest.mark.parametrize("provider", [None, "", "   "])
def test_save_config_without_or_blank_provider_keeps_existing(env_file, provider):
    path, _ = env_file
    model_config.save_config(default_model="new-default", provider=provider)
    text = path.read_text(encoding="utf-8")
    assert "FLUXCV_PROVIDER=deepseek" in text
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert os.environ["FLUXCV_PROVIDER"] == "deepseek"


def test_save_config_without_key_keeps_existing_key_and_instructor_omitted_falls_back(env_file):
    path, _ = env_file
    model_config.save_config(default_model="newer-default", instructor_model=None, api_key=None, base_url=None)
    text = path.read_text(encoding="utf-8")
    assert f"FLUXCV_API_KEY={OLD_KEY}" in text
    assert "INSTRUCTOR_MODEL=old-instructor" in text
    assert "DEFAULT_MODEL=newer-default" in text
    assert settings.INSTRUCTOR_MODEL == "newer-default"
    assert settings.FLUXCV_API_KEY == OLD_KEY


def test_external_refresh_does_not_revert_omitted_instructor_runtime_fallback(env_file):
    path, _ = env_file
    model_config.save_config(default_model="newer-default", instructor_model=None)
    assert settings.INSTRUCTOR_MODEL == "newer-default"

    # Another process changes an unrelated key; the INSTRUCTOR_MODEL line is untouched.
    text = path.read_text(encoding="utf-8").replace(
        "DEFAULT_MODEL=newer-default", "DEFAULT_MODEL=external-default"
    )
    path.write_text(text, encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "external-default"
    assert settings.INSTRUCTOR_MODEL == "newer-default"


def test_clear_key_empties_active_and_commented_lines_and_runtime(env_file):
    path, reset_calls = env_file
    path.write_text(
        "# comment line\n"
        "  FLUXCV_API_KEY = " + OLD_KEY + "\n"
        f"# FLUXCV_API_KEY={OLD_KEY}\n"
        f"FLUXCV_API_KEY={OLD_KEY}\n"
        "FLUXCV_BASE_URL=https://old.example/v1\n"
        "DEFAULT_MODEL=old-default\n",
        encoding="utf-8",
    )
    model_config.clear_api_key()
    text = path.read_text(encoding="utf-8")
    assert OLD_KEY not in text
    assert "  FLUXCV_API_KEY =" in text
    assert "# FLUXCV_API_KEY=" in text
    assert "FLUXCV_BASE_URL=https://old.example/v1" in text
    assert "DEFAULT_MODEL=old-default" in text
    assert settings.FLUXCV_API_KEY is None
    assert settings.has_api_key is False
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert "FLUXCV_API_KEY" not in os.environ
    assert app_config._ENV_SIGNATURE == app_config._file_signature(path)
    assert reset_calls == [True]

    model_config.clear_api_key()
    assert path.read_text(encoding="utf-8").count("FLUXCV_API_KEY=") >= 1
    assert settings.FLUXCV_API_KEY is None


def test_clear_key_appends_empty_line_when_none_exists(env_file):
    path, _ = env_file
    path.write_text("DEFAULT_MODEL=only\n", encoding="utf-8")
    model_config.clear_api_key()
    assert "FLUXCV_API_KEY=" in path.read_text(encoding="utf-8")


def test_atomic_write_failure_keeps_env_and_runtime_and_cleans_temp(env_file, monkeypatch):
    path, reset_calls = env_file
    before = path.read_text(encoding="utf-8")
    before_key = settings.FLUXCV_API_KEY

    def fail_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(model_config.os, "replace", fail_replace)
    with pytest.raises(OSError):
        model_config.save_config(default_model="new-default", instructor_model=None,
                                 api_key=NEW_KEY, base_url="https://new.example/v1")
    assert path.read_text(encoding="utf-8") == before
    assert settings.DEFAULT_MODEL == "old-default"
    assert settings.FLUXCV_API_KEY == before_key
    assert reset_calls == []
    leftovers = [p.name for p in path.parent.iterdir() if p.name != ".env"]
    assert leftovers == []


@pytest.mark.skipif(os.name == "nt", reason="POSIX mode bits")
def test_atomic_write_uses_restricted_temp_permissions(env_file):
    path, _ = env_file
    model_config.save_config(default_model="new-default", instructor_model=None,
                             api_key=None, base_url=None)
    assert (path.stat().st_mode & 0o777) == 0o600


def test_cleared_env_file_reads_back_as_not_configured(tmp_path):
    path = tmp_path / "cleared.env"
    path.write_text("FLUXCV_API_KEY=\nDEFAULT_MODEL=m\nFLUXCV_BASE_URL=https://x.example/v1\n", encoding="utf-8")
    env = dict(os.environ)
    env["FLUXCV_ENV_FILE"] = str(path)
    env.pop("FLUXCV_API_KEY", None)
    backend = Path(__file__).resolve().parent.parent
    out = subprocess.run(
        [sys.executable, "-c", "import app.config as c; print(c.settings.has_api_key); print(c.settings.FLUXCV_API_KEY)"],
        cwd=backend, env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    assert out[0] == "False"
    assert out[1] in ("None", "")
