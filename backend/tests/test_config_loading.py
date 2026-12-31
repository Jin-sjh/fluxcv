"""Config loading priority and in-process .env refresh."""

import logging
import os
import subprocess
import sys
from pathlib import Path

import app.config as app_config
from app.config import Settings, settings

BACKEND_DIR = Path(__file__).resolve().parent.parent

_CLEAN_KEYS = (
    "FLUXCV_API_KEY",
    "FLUXCV_BASE_URL",
    "DEFAULT_MODEL",
    "INSTRUCTOR_MODEL",
    "FLUXCV_PROVIDER",
    "FLUXCV_PRICING_FILE",
    "FLUXCV_SIGNUP_CREDITS",
)


def _subprocess_env(env_file: Path, extra: dict) -> dict:
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("LLM_PURPOSE_") or key in _CLEAN_KEYS:
            env.pop(key, None)
    env["FLUXCV_ENV_FILE"] = str(env_file)
    env.update(extra)
    return env


def _run_import(env_file: Path, extra: dict = None) -> list:
    script = (
        "import os, app.config as c; "
        "print(c.settings.FLUXCV_BASE_URL); "
        "print(c.settings.DEFAULT_MODEL); "
        "print(c.settings.INSTRUCTOR_MODEL); "
        "print(c.settings.FLUXCV_PROVIDER); "
        "print(c.settings.FLUXCV_PRICING_FILE); "
        "print(c.settings.FLUXCV_API_KEY); "
        "print(os.environ.get('FLUXCV_BASE_URL')); "
        "print(os.environ.get('LLM_PURPOSE_RESUME_SELECTION_TIMEOUT')); "
        "print(c.settings.FLUXCV_SIGNUP_CREDITS)"
    )
    out = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_DIR,
        env=_subprocess_env(env_file, extra or {}),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return out


def _clean_process_keys(monkeypatch):
    for key in _CLEAN_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key in list(os.environ):
        if key.startswith("LLM_PURPOSE_"):
            monkeypatch.delenv(key, raising=False)


def test_process_env_wins_over_env_file(tmp_path):
    path = tmp_path / "conflict.env"
    path.write_text(
        "FLUXCV_BASE_URL=https://file.example/v1\n"
        "DEFAULT_MODEL=file-default\n"
        "INSTRUCTOR_MODEL=file-instructor\n",
        encoding="utf-8",
    )
    out = _run_import(path, {"FLUXCV_BASE_URL": "https://process.example/v1"})
    # base_url: process env wins; the other keys come from the .env file.
    assert out[0] == "https://process.example/v1"
    assert out[1] == "file-default"
    assert out[2] == "file-instructor"
    assert out[6] == "https://process.example/v1"


def test_env_file_only_keys_are_loaded_into_settings_and_environ(tmp_path):
    path = tmp_path / "only.env"
    path.write_text(
        "DEFAULT_MODEL=file-default\n"
        "FLUXCV_PROVIDER=deepseek\n"
        "FLUXCV_PRICING_FILE=/tmp/custom-pricing.json\n"
        "LLM_PURPOSE_RESUME_SELECTION_TIMEOUT=17\n",
        encoding="utf-8",
    )
    out = _run_import(path)
    assert out[0] == "https://api.openai.com/v1"
    assert out[1] == "file-default"
    assert out[3] == "deepseek"
    assert out[4] == "/tmp/custom-pricing.json"
    assert out[5] == "None"
    assert out[7] == "17"


def test_refresh_same_path_applies_changes_and_returns_true(tmp_path, monkeypatch):
    _clean_process_keys(monkeypatch)
    path = tmp_path / ".env"
    path.write_text(
        "DEFAULT_MODEL=old-default\n"
        "FLUXCV_BASE_URL=https://old.example/v1\n"
        "INSTRUCTOR_MODEL=old-instructor\n"
        "FLUXCV_API_KEY=old-secret\n"
        "FLUXCV_PROVIDER=moonshot\n"
        "FLUXCV_PRICING_FILE=/tmp/old-pricing.json\n"
        "LLM_PURPOSE_CONFIG_REFRESH_DEMO=1\n"
        "OTHER_CONFIG_KEY=old\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("LLM_PURPOSE_CONFIG_REFRESH_DEMO", raising=False)
    monkeypatch.delenv("OTHER_CONFIG_KEY", raising=False)
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "before-path-change")
    # A changed ENV_PATH only reseeds the baseline and never overwrites runtime values.
    assert app_config.refresh_settings_from_env_file() is False
    assert settings.DEFAULT_MODEL == "before-path-change"
    assert "DEFAULT_MODEL" not in os.environ

    path.write_text(
        "DEFAULT_MODEL=new-default\n"
        "FLUXCV_BASE_URL=https://new.example/v1\n"
        "INSTRUCTOR_MODEL=new-instructor\n"
        "FLUXCV_API_KEY=new-secret\n"
        "FLUXCV_PROVIDER=deepseek\n"
        "FLUXCV_PRICING_FILE=/tmp/new-pricing.json\n"
        "LLM_PURPOSE_CONFIG_REFRESH_DEMO=2\n"
        "OTHER_CONFIG_KEY=new\n",
        encoding="utf-8",
    )
    # Same-size immediate rewrites can share an NTFS mtime tick; make the
    # signature change deterministic without relying on mtime resolution.
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "new-default"
    assert settings.FLUXCV_BASE_URL == "https://new.example/v1"
    assert settings.INSTRUCTOR_MODEL == "new-instructor"
    assert settings.FLUXCV_API_KEY == "new-secret"
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert settings.FLUXCV_PRICING_FILE == "/tmp/new-pricing.json"
    assert os.environ["DEFAULT_MODEL"] == "new-default"
    assert os.environ["FLUXCV_BASE_URL"] == "https://new.example/v1"
    assert os.environ["FLUXCV_API_KEY"] == "new-secret"
    assert os.environ["FLUXCV_PROVIDER"] == "deepseek"
    assert os.environ["FLUXCV_PRICING_FILE"] == "/tmp/new-pricing.json"
    assert os.environ["LLM_PURPOSE_CONFIG_REFRESH_DEMO"] == "2"
    assert os.environ["OTHER_CONFIG_KEY"] == "new"
    # Unchanged signature and content is a no-op.
    assert app_config.refresh_settings_from_env_file() is False


def test_refresh_deleted_keys_restore_defaults_and_clear_environ(tmp_path, monkeypatch):
    _clean_process_keys(monkeypatch)
    path = tmp_path / ".env"
    path.write_text("DEFAULT_MODEL=seed\n", encoding="utf-8")
    monkeypatch.delenv("LLM_PURPOSE_CONFIG_REFRESH_DEL", raising=False)
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    assert app_config.refresh_settings_from_env_file() is False

    path.write_text(
        "DEFAULT_MODEL=custom-default\n"
        "FLUXCV_BASE_URL=https://custom.example/v1\n"
        "INSTRUCTOR_MODEL=custom-instructor\n"
        "FLUXCV_API_KEY=secret-value\n"
        "FLUXCV_PROVIDER=deepseek\n"
        "FLUXCV_PRICING_FILE=/tmp/pricing.json\n"
        "LLM_PURPOSE_CONFIG_REFRESH_DEL=9\n",
        encoding="utf-8",
    )
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.FLUXCV_PROVIDER == "deepseek"
    assert os.environ["FLUXCV_PROVIDER"] == "deepseek"

    path.write_text("DEFAULT_MODEL=only-default\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "only-default"
    assert settings.FLUXCV_BASE_URL == "https://api.openai.com/v1"
    assert settings.INSTRUCTOR_MODEL == "gpt-4o-mini"
    assert settings.FLUXCV_API_KEY is None
    assert settings.FLUXCV_PROVIDER == "auto"
    assert settings.FLUXCV_PRICING_FILE is None
    assert os.environ["DEFAULT_MODEL"] == "only-default"
    for key in (
        "FLUXCV_BASE_URL",
        "INSTRUCTOR_MODEL",
        "FLUXCV_API_KEY",
        "FLUXCV_PROVIDER",
        "FLUXCV_PRICING_FILE",
        "LLM_PURPOSE_CONFIG_REFRESH_DEL",
    ):
        assert key not in os.environ


def test_refresh_path_change_only_reseeds_baseline(tmp_path, monkeypatch):
    _clean_process_keys(monkeypatch)
    path_a = tmp_path / "a.env"
    path_b = tmp_path / "b.env"
    path_a.write_text("DEFAULT_MODEL=from-a\n", encoding="utf-8")
    path_b.write_text("DEFAULT_MODEL=from-b\n", encoding="utf-8")
    monkeypatch.setattr(app_config, "ENV_PATH", path_a)
    monkeypatch.setattr(settings, "DEFAULT_MODEL", "runtime-model")
    assert app_config.refresh_settings_from_env_file() is False
    assert settings.DEFAULT_MODEL == "runtime-model"
    assert "DEFAULT_MODEL" not in os.environ

    path_a.write_text("DEFAULT_MODEL=from-a-2\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "from-a-2"

    monkeypatch.setattr(app_config, "ENV_PATH", path_b)
    assert app_config.refresh_settings_from_env_file() is False
    assert settings.DEFAULT_MODEL == "from-a-2"

    path_b.write_text("DEFAULT_MODEL=from-b-2\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "from-b-2"


def test_database_settings_defaults_and_parsing(monkeypatch):
    monkeypatch.delenv("FLUXCV_DATABASE_URL", raising=False)
    monkeypatch.delenv("FLUXCV_SEED_DEMO_DATA", raising=False)
    default = Settings(_env_file=None)
    assert default.FLUXCV_SEED_DEMO_DATA is False
    assert default.FLUXCV_DATABASE_URL is None
    assert default.fluxcv_database_url is None

    configured = Settings(
        _env_file=None,
        FLUXCV_DATABASE_URL="  postgresql://fluxcv:secret@127.0.0.1:5432/fluxcv  ",
        FLUXCV_SEED_DEMO_DATA="true",
    )
    assert configured.fluxcv_database_url == "postgresql://fluxcv:secret@127.0.0.1:5432/fluxcv"
    assert configured.FLUXCV_SEED_DEMO_DATA is True

    blank = Settings(_env_file=None, FLUXCV_DATABASE_URL="   ", FLUXCV_SEED_DEMO_DATA="false")
    assert blank.fluxcv_database_url is None
    assert blank.FLUXCV_SEED_DEMO_DATA is False


def test_supabase_settings_and_legacy_env_vars_are_removed(monkeypatch):
    assert "SUPABASE_URL" not in Settings.model_fields
    assert "SUPABASE_KEY" not in Settings.model_fields
    assert not hasattr(Settings, "has_supabase")

    monkeypatch.setenv("SUPABASE_URL", "https://legacy-project.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "legacy-service-role-key")
    configured = Settings(_env_file=None)
    assert not hasattr(configured, "SUPABASE_URL")
    assert not hasattr(configured, "SUPABASE_KEY")
    assert not hasattr(configured, "has_supabase")
    assert "legacy-project.supabase.co" not in configured.model_dump_json()
    assert "legacy-service-role-key" not in configured.model_dump_json()


def test_refresh_coerces_env_values_to_setting_types(tmp_path, monkeypatch):
    _clean_process_keys(monkeypatch)
    # The test harness sets DATA_DIR in the process env; let .env own it here.
    monkeypatch.setattr(app_config, "_PROCESS_ENV_KEYS", app_config._PROCESS_ENV_KEYS - {"DATA_DIR"})
    monkeypatch.delenv("DATA_DIR", raising=False)
    path = tmp_path / ".env"
    path.write_text("DEFAULT_MODEL=seed\n", encoding="utf-8")
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    assert app_config.refresh_settings_from_env_file() is False

    data_dir = tmp_path / "runtime-data"
    path.write_text(
        f"DEFAULT_MODEL=changed\nDATA_DIR={data_dir.as_posix()}\nDEBUG=true\n",
        encoding="utf-8",
    )
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "changed"
    assert isinstance(settings.DATA_DIR, Path)
    assert settings.DATA_DIR == data_dir
    assert settings.DEBUG is True


def test_refresh_ignores_invalid_provider_and_warns(tmp_path, monkeypatch, caplog):
    _clean_process_keys(monkeypatch)
    path = tmp_path / ".env"
    path.write_text("DEFAULT_MODEL=seed\n", encoding="utf-8")
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    assert app_config.refresh_settings_from_env_file() is False

    path.write_text("FLUXCV_PROVIDER=moonshot\nDEFAULT_MODEL=first\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.FLUXCV_PROVIDER == "moonshot"
    assert os.environ["FLUXCV_PROVIDER"] == "moonshot"

    caplog.set_level(logging.WARNING)
    path.write_text("FLUXCV_PROVIDER=not-a-provider\nDEFAULT_MODEL=second\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.DEFAULT_MODEL == "second"
    assert settings.FLUXCV_PROVIDER == "moonshot"
    assert os.environ["FLUXCV_PROVIDER"] == "moonshot"
    assert any(
        record.levelno == logging.WARNING and "FLUXCV_PROVIDER" in record.getMessage()
        for record in caplog.records
    )



def test_signup_credits_defaults_range_and_process_env_priority(tmp_path, monkeypatch):
    monkeypatch.delenv("FLUXCV_SIGNUP_CREDITS", raising=False)
    default = Settings(_env_file=None)
    assert default.FLUXCV_SIGNUP_CREDITS == 100

    path = tmp_path / "credits.env"
    path.write_text("FLUXCV_SIGNUP_CREDITS=250\n", encoding="utf-8")
    out = _run_import(path)
    assert out[8] == "250"

    process_out = _run_import(path, {"FLUXCV_SIGNUP_CREDITS": "7"})
    assert process_out[8] == "7"

    boundary_zero = _run_import(path, {"FLUXCV_SIGNUP_CREDITS": "0"})
    assert boundary_zero[8] == "0"
    boundary_max = _run_import(path, {"FLUXCV_SIGNUP_CREDITS": "1000000"})
    assert boundary_max[8] == "1000000"


def test_signup_credits_startup_rejects_invalid_values_without_leaking_secret(tmp_path):
    path = tmp_path / "empty.env"
    path.write_text("", encoding="utf-8")
    secret = "signup-secret-sentinel"
    for invalid in ("-1", "abc", "1000001", "1.5", "true", ""):
        result = subprocess.run(
            [sys.executable, "-c", "import app.config"],
            cwd=BACKEND_DIR,
            env=_subprocess_env(
                path,
                {
                    "FLUXCV_SIGNUP_CREDITS": invalid,
                    "FLUXCV_API_KEY": secret,
                },
            ),
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0, invalid
        combined = result.stdout + result.stderr
        assert secret not in combined
        assert "FLUXCV_API_KEY" not in combined or secret not in combined


def test_refresh_signup_credits_applies_valid_ignores_invalid_and_restores_default(
    tmp_path, monkeypatch, caplog
):
    _clean_process_keys(monkeypatch)
    path = tmp_path / ".env"
    path.write_text("DEFAULT_MODEL=seed\n", encoding="utf-8")
    monkeypatch.setattr(app_config, "ENV_PATH", path)
    assert app_config.refresh_settings_from_env_file() is False
    assert settings.FLUXCV_SIGNUP_CREDITS == 100

    path.write_text(
        "DEFAULT_MODEL=first\nFLUXCV_SIGNUP_CREDITS=250\n", encoding="utf-8"
    )
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.FLUXCV_SIGNUP_CREDITS == 250
    assert os.environ["FLUXCV_SIGNUP_CREDITS"] == "250"

    caplog.set_level(logging.WARNING)
    remaining = "250"
    for index, invalid in enumerate(("-1", "abc", "1000001", "1.5", "")):
        path.write_text(
            f"DEFAULT_MODEL=model-{index}\nFLUXCV_SIGNUP_CREDITS={invalid}\n",
            encoding="utf-8",
        )
        if invalid == "":
            assert app_config.refresh_settings_from_env_file() is True
        else:
            assert app_config.refresh_settings_from_env_file() is True
        assert settings.DEFAULT_MODEL == f"model-{index}"
        assert settings.FLUXCV_SIGNUP_CREDITS == 250
        assert remaining == "250"
    assert any(
        record.levelno == logging.WARNING
        and "FLUXCV_SIGNUP_CREDITS" in record.getMessage()
        for record in caplog.records
    )

    # 注意：写入内容须与上一轮不同字节长度，否则在本机 Windows 文件系统上
    # 快速连写可能 st_mtime_ns 不变，(path, mtime_ns, size) 签名相同会被
    # refresh_settings_from_env_file 误判为"未变更"而短路返回 False。
    path.write_text("DEFAULT_MODEL=second-model\nFLUXCV_SIGNUP_CREDITS=0\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.FLUXCV_SIGNUP_CREDITS == 0
    assert os.environ["FLUXCV_SIGNUP_CREDITS"] == "0"

    path.write_text("DEFAULT_MODEL=only\n", encoding="utf-8")
    assert app_config.refresh_settings_from_env_file() is True
    assert settings.FLUXCV_SIGNUP_CREDITS == 100
    assert "FLUXCV_SIGNUP_CREDITS" not in os.environ
