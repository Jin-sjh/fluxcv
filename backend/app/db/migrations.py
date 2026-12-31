"""Versioned schema migrations applied under a PostgreSQL advisory lock."""

import logging

from app.db.connection import get_connection, jsonb
from app.db.point_expressions import synthesize_default_expression

logger = logging.getLogger(__name__)

# Fixed application-wide advisory lock key (0x6678_6376).
MIGRATION_LOCK_KEY = 1719165814

_MIGRATION_FAILED_MESSAGE = (
    "PostgreSQL migration failed; see server logs for details"
)


def _migrate_point_expressions(connection) -> None:
    """版本 4：给存量点逐点补一条默认表达（D6）。

    用共享助手 synthesize_default_expression 合成，source/created_at
    覆盖为点自身的来源/创建时间；旧键（line/tags/metric）原样保留，
    成为默认表达镜像。已有非空 expressions 的点整点跳过，重复执行幂等。
    """
    rows = connection.execute(
        "SELECT user_id, data FROM point_libraries"
    ).fetchall()
    for row in rows:
        data = row["data"]
        points = data.get("points")
        if not points:
            continue
        changed = False
        for point in points.values():
            if point.get("expressions"):
                continue
            expression = synthesize_default_expression(
                point.get("line"),
                point.get("tags") or [],
                point.get("metric"),
            )
            # D6（design L103）：调用方按点来源/点创建时间覆盖助手默认值
            if point.get("source"):
                expression["source"] = point["source"]
            if point.get("created_at"):
                expression["created_at"] = point["created_at"]
            point["expressions"] = [expression]
            changed = True
        if changed:
            connection.execute(
                "UPDATE point_libraries SET data = %s WHERE user_id = %s",
                (jsonb(data), row["user_id"]),
            )


MIGRATIONS = [
    (
        1,
        "create_storage_tables",
        [
            """
            CREATE TABLE accounts (
                username_lower text PRIMARY KEY,
                username text NOT NULL,
                user_id text NOT NULL UNIQUE,
                password_hash text NOT NULL,
                password_version integer NOT NULL DEFAULT 1,
                active_sessions jsonb NOT NULL DEFAULT '[]'::jsonb,
                is_demo boolean NOT NULL DEFAULT false,
                created_at timestamptz NOT NULL
            )
            """,
            """
            CREATE TABLE user_profiles (
                user_id text PRIMARY KEY,
                profile jsonb NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE TABLE point_libraries (
                user_id text PRIMARY KEY,
                data jsonb NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE TABLE point_library_backups (
                id bigserial PRIMARY KEY,
                user_id text NOT NULL,
                name text NOT NULL UNIQUE,
                data jsonb NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE INDEX point_library_backups_user_id_idx
            ON point_library_backups (user_id)
            """,
            """
            CREATE TABLE resume_snapshots (
                user_id text PRIMARY KEY,
                data jsonb NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE TABLE chat_sessions (
                session_id text PRIMARY KEY,
                data jsonb NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE TABLE llm_usage_events (
                id bigserial PRIMARY KEY,
                "time" timestamptz NOT NULL,
                purpose text NOT NULL,
                model text NOT NULL,
                attempts integer NOT NULL,
                outcome text NOT NULL,
                prompt_tokens integer NOT NULL,
                completion_tokens integer NOT NULL,
                tokens_estimated boolean NOT NULL,
                total_tokens integer,
                reasoning_tokens integer,
                cached_tokens integer,
                latency_ms integer,
                provider text,
                outcome_reason text,
                cost double precision,
                currency text
            )
            """,
            """
            CREATE INDEX llm_usage_events_purpose_idx
            ON llm_usage_events (purpose)
            """,
        ],
        None,
    ),
    (
        2,
        "account_governance",
        [
            """
            ALTER TABLE accounts
                ADD COLUMN status text NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'disabled')),
                ADD COLUMN disabled_at timestamptz,
                ADD COLUMN disabled_reason text
            """,
            """
            CREATE TABLE account_events (
                id bigserial PRIMARY KEY,
                user_id text NOT NULL,
                username text NOT NULL,
                action text NOT NULL
                    CHECK (action IN ('disable', 'enable', 'revoke_sessions', 'delete')),
                reason text,
                created_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE INDEX account_events_created_at_idx
            ON account_events (created_at, id)
            """,
        ],
        None,
    ),
    (
        3,
        "credits_billing",
        [
            """
            CREATE TABLE credit_wallets (
                user_id text PRIMARY KEY,
                balance integer NOT NULL DEFAULT 0,
                created_at timestamptz NOT NULL DEFAULT now(),
                updated_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE TABLE credit_transactions (
                id bigserial PRIMARY KEY,
                user_id text NOT NULL,
                action text NOT NULL
                    CHECK (action IN ('signup', 'usage', 'admin_adjust')),
                delta integer NOT NULL CHECK (delta <> 0),
                balance_after integer NOT NULL,
                reason text,
                purpose text,
                model text,
                total_tokens integer,
                usage_event_id bigint,
                created_at timestamptz NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE INDEX credit_transactions_created_at_idx
            ON credit_transactions (created_at, id)
            """,
            """
            CREATE INDEX credit_transactions_user_id_created_at_idx
            ON credit_transactions (user_id, created_at, id)
            """,
            """
            CREATE UNIQUE INDEX credit_transactions_usage_event_id_key
            ON credit_transactions (usage_event_id)
            WHERE usage_event_id IS NOT NULL
            """,
        ],
        None,
    ),
    (
        4,
        "point_expressions_v4",
        [],
        _migrate_point_expressions,
    ),
]


def _log_failure(version, exc: Exception) -> None:
    # Avoid lastResort stderr noise in CLI runs that have no logging configured;
    # when logging is configured (server/tests), record only version and type.
    if logger.hasHandlers():
        logger.error(
            "Schema migration failed (version=%s, error=%s)",
            version,
            type(exc).__name__,
        )


def apply_migrations() -> int:
    """Apply pending migrations atomically and return the latest version."""
    current_version = None
    try:
        with get_connection() as connection:
            connection.execute(
                "SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,)
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version integer PRIMARY KEY,
                    name text NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            applied = {
                row["version"]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations"
                ).fetchall()
            }
            for version, name, statements, python_fn in MIGRATIONS:
                if version in applied:
                    continue
                current_version = version
                for statement in statements:
                    connection.execute(statement)
                if python_fn is not None:
                    python_fn(connection)
                connection.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                    (version, name),
                )
                applied.add(version)
            latest = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()["version"]
            return int(latest)
    except RuntimeError:
        # Missing URL / unreachable connection errors are already fixed and safe.
        raise
    except Exception as exc:
        _log_failure(current_version, exc)
        raise RuntimeError(_MIGRATION_FAILED_MESSAGE) from exc


def ensure_schema() -> int:
    """Startup entry point: apply any pending migrations."""
    return apply_migrations()
