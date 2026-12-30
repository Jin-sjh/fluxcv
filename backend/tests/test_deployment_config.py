"""Static checks for Compose, environment examples, and CI deployment config."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"
DEPLOY_ENV_EXAMPLE = REPO_ROOT / "deploy" / "config.env.example"
BACKEND_ENV_EXAMPLE = REPO_ROOT / "backend" / ".env.example"
GITIGNORE_PATH = REPO_ROOT / ".gitignore"
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _as_dict(value):
    assert isinstance(value, dict)
    return value


def _as_list(value):
    assert isinstance(value, list)
    return value


def test_compose_postgres_service_is_private_and_durable():
    compose = _as_dict(_load_yaml(COMPOSE_PATH))
    services = _as_dict(compose["services"])
    postgres = _as_dict(services["postgres"])

    assert postgres["image"] == "postgres:18-alpine"
    assert postgres["restart"] == "unless-stopped"
    assert "ports" not in postgres

    env = _as_dict(postgres["environment"])
    assert env["POSTGRES_USER"] == "fluxcv"
    assert env["POSTGRES_DB"] == "fluxcv"
    assert env["POSTGRES_PASSWORD"].startswith("${POSTGRES_PASSWORD:?")
    assert "POSTGRES_PASSWORD" in env["POSTGRES_PASSWORD"]

    volumes = _as_list(postgres["volumes"])
    assert "postgres-data:/var/lib/postgresql" in volumes
    assert not any("deploy/config" in str(entry) for entry in volumes)

    healthcheck = _as_dict(postgres["healthcheck"])
    health_test = healthcheck["test"]
    if isinstance(health_test, list):
        health_command = " ".join(str(part) for part in health_test)
    else:
        health_command = str(health_test)
    assert "pg_isready" in health_command
    assert "-U fluxcv" in health_command
    assert "-d fluxcv" in health_command
    assert healthcheck["interval"] == "10s"
    assert healthcheck["timeout"] == "5s"
    assert healthcheck["retries"] == 5

    logging_config = _as_dict(postgres["logging"])
    assert logging_config["driver"] == "json-file"
    options = _as_dict(logging_config["options"])
    assert options["max-size"] == "10m"
    assert options["max-file"] == "3"


def test_compose_backend_depends_on_postgres_and_receives_database_env():
    compose = _as_dict(_load_yaml(COMPOSE_PATH))
    services = _as_dict(compose["services"])
    backend = _as_dict(services["backend"])

    depends_on = _as_dict(backend["depends_on"])
    assert _as_dict(depends_on["postgres"])["condition"] == "service_healthy"

    env = _as_dict(backend["environment"])
    assert (
        env["FLUXCV_DATABASE_URL"]
        == "postgresql://fluxcv:${POSTGRES_PASSWORD}@postgres:5432/fluxcv"
    )
    assert env["FLUXCV_SEED_DEMO_DATA"] == "true"

    volumes = _as_list(backend["volumes"])
    assert "backend-data:/app/data" in volumes
    assert "./deploy/config:/app/config" in volumes

    top_volumes = _as_dict(compose["volumes"])
    assert "postgres-data" in top_volumes
    assert "backend-data" in top_volumes


def test_env_examples_document_postgres_and_remove_supabase():
    for path in (DEPLOY_ENV_EXAMPLE, BACKEND_ENV_EXAMPLE):
        text = path.read_text(encoding="utf-8")
        assert "SUPABASE" not in text.upper(), path
        assert "FLUXCV_DATABASE_URL=" in text, path
        assert "replace_me" in text, path
        assert "# FLUXCV_SEED_DEMO_DATA=false" in text, path

    deploy_text = DEPLOY_ENV_EXAMPLE.read_text(encoding="utf-8")
    # Compose injects the real URL; the Compose env example keeps it commented.
    deploy_active_lines = [
        line
        for line in deploy_text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert not any(line.startswith("FLUXCV_DATABASE_URL=") for line in deploy_active_lines)

    backend_text = BACKEND_ENV_EXAMPLE.read_text(encoding="utf-8")
    assert (
        "FLUXCV_DATABASE_URL=postgresql://fluxcv:replace_me@127.0.0.1:5432/fluxcv"
        in backend_text
    )


def test_gitignore_ignores_runtime_and_backups_but_tracks_demo_fixtures():
    ignore_text = GITIGNORE_PATH.read_text(encoding="utf-8")
    ignored_lines = {
        line.strip()
        for line in ignore_text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert "backups/" in ignored_lines
    assert ".env" in ignored_lines
    assert "docker-compose.override.yml" in ignored_lines
    assert "backend/data/user_*.json" in ignored_lines
    assert "!backend/data/user_demo_*.json" in ignored_lines
    assert "!backend/data/user_fullstack_001.json" in ignored_lines
    assert "!backend/data/user_foauujth.json" in ignored_lines
    assert "backend/data/chat_sessions.json" not in ignored_lines

    data_dir = REPO_ROOT / "backend" / "data"
    for name in (
        "user_demo_001.json",
        "user_demo_002.json",
        "user_demo_003.json",
        "user_demo_showcase.json",
        "user_fullstack_001.json",
        "user_foauujth.json",
        "chat_sessions.json",
    ):
        assert (data_dir / name).is_file(), name


def _step_run_text(step):
    return str(_as_dict(step).get("run", ""))


def test_ci_backend_job_has_postgres_service_and_test_database_env():
    workflow = _as_dict(_load_yaml(CI_WORKFLOW_PATH))
    jobs = _as_dict(workflow["jobs"])
    backend = _as_dict(jobs["backend"])

    services = _as_dict(backend["services"])
    postgres = _as_dict(services["postgres"])
    assert postgres["image"] == "postgres:18-alpine"

    service_env = _as_dict(postgres["env"])
    assert service_env["POSTGRES_USER"] == "fluxcv"
    assert service_env["POSTGRES_PASSWORD"] == "fluxcv_ci_password"
    assert service_env["POSTGRES_DB"] == "fluxcv_test"
    assert [str(port) for port in _as_list(postgres["ports"])] == ["5432:5432"]

    options = str(postgres["options"])
    assert '--health-cmd "pg_isready -U fluxcv -d fluxcv_test"' in options
    assert "--health-interval 5s" in options
    assert "--health-timeout 5s" in options
    assert "--health-retries 10" in options

    job_env = _as_dict(backend["env"])
    test_url = job_env["FLUXCV_TEST_DATABASE_URL"]
    assert (
        test_url
        == "postgresql://fluxcv:fluxcv_ci_password@127.0.0.1:5432/fluxcv_test"
    )
    assert test_url.rsplit("/", 1)[-1].endswith("_test")
    assert "FLUXCV_DATABASE_URL" not in job_env
    assert "FLUXCV_DATABASE_URL" not in workflow.get("env", {})


def test_ci_keeps_required_checks_step_order_and_pinned_actions():
    workflow = _as_dict(_load_yaml(CI_WORKFLOW_PATH))
    jobs = _as_dict(workflow["jobs"])

    backend_steps = [_as_dict(step) for step in _as_list(jobs["backend"]["steps"])]
    assert [step["name"] for step in backend_steps if "name" in step] == [
        "Install dependencies",
        "Audit Python dependencies",
        "Run pytest",
    ]
    backend_runs = "\n".join(_step_run_text(step) for step in backend_steps)
    assert "python -m pip install -r requirements.txt pytest pip-audit" in backend_runs
    assert "python -m pip_audit -r requirements.txt" in backend_runs
    assert "python -m pytest -q tests" in backend_runs

    frontend_steps = [_as_dict(step) for step in _as_list(jobs["frontend"]["steps"])]
    assert [step["name"] for step in frontend_steps if "name" in step] == [
        "Install dependencies",
        "Type check",
        "Lint",
        "Build static export",
        "Audit production dependencies",
    ]
    frontend_runs = "\n".join(_step_run_text(step) for step in frontend_steps)
    assert "npx tsc --noEmit" in frontend_runs
    assert "npm run lint" in frontend_runs
    assert "npm run build" in frontend_runs
    assert (
        "npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org"
        in frontend_runs
    )

    commit_steps = [_as_dict(step) for step in _as_list(jobs["commit-messages"]["steps"])]
    assert [step["name"] for step in commit_steps if "name" in step] == [
        "Check commit messages in range"
    ]
    commit_runs = "\n".join(_step_run_text(step) for step in commit_steps)
    assert 'sh tools/check-commit-msg.sh --range "$range"' in commit_runs

    for job in jobs.values():
        for step in _as_list(_as_dict(job).get("steps", [])):
            uses = _as_dict(step).get("uses")
            if uses is None:
                continue
            assert "@" in str(uses), uses
            action, ref = str(uses).split("@", 1)
            assert action, uses
            assert len(ref) == 40 and all(
                char in "0123456789abcdef" for char in ref
            ), uses
