"""PostgreSQL-backed data access layer.

All runtime persistence goes through ``app.db.connection``. Importing this
module never opens a database connection; migrations and demo seeding are
explicit operations (startup lifespan or CLI).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import settings
from app.db.connection import get_connection, jsonb
from app.db.documents import PROFILE_EXTRA_KEYS
from app.db.ids import USER_ID_MAX_CHARS, _encoded_user_id, validate_user_id
from app.exceptions import PointLibraryException
from app.utils import get_logger

logger = get_logger(__name__)

DATA_DIR = settings.DATA_DIR

# Internal document tables and their JSONB value column; never user input.
_DOCUMENT_COLUMNS = {
    "user_profiles": "profile",
    "point_libraries": "data",
    "resume_snapshots": "data",
    "chat_sessions": "data",
}


def _load_json_document(table: str, key_column: str, key: str) -> Optional[Any]:
    value_column = _DOCUMENT_COLUMNS[table]
    with get_connection() as connection:
        row = connection.execute(
            f"SELECT {value_column} FROM {table} WHERE {key_column} = %s",
            (key,),
        ).fetchone()
    return row[value_column] if row is not None else None


def _upsert_json_document(table: str, key_column: str, key: str, data: Any) -> None:
    value_column = _DOCUMENT_COLUMNS[table]
    with get_connection() as connection:
        connection.execute(
            f"INSERT INTO {table} ({key_column}, {value_column}) VALUES (%s, %s) "
            f"ON CONFLICT ({key_column}) DO UPDATE SET "
            f"{value_column} = EXCLUDED.{value_column}, updated_at = now()",
            (key, jsonb(data)),
        )


def _delete_json_document(table: str, key_column: str, key: str) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            f"DELETE FROM {table} WHERE {key_column} = %s RETURNING {key_column}",
            (key,),
        ).fetchone()
    return row is not None


def _backup_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def insert_llm_usage_row(connection: Any, row: dict) -> int:
    """Insert one usage event inside the caller's transaction and return its id."""
    inserted = connection.execute(
        """
        INSERT INTO llm_usage_events (
            "time", purpose, model, attempts, outcome,
            prompt_tokens, completion_tokens, tokens_estimated,
            total_tokens, reasoning_tokens, cached_tokens, latency_ms,
            provider, outcome_reason, cost, currency
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        RETURNING id
        """,
        (
            row["time"],
            row["purpose"],
            row["model"],
            row["attempts"],
            row["outcome"],
            row["prompt_tokens"],
            row["completion_tokens"],
            row["tokens_estimated"],
            row.get("total_tokens"),
            row.get("reasoning_tokens"),
            row.get("cached_tokens"),
            row.get("latency_ms"),
            row.get("provider"),
            row.get("outcome_reason"),
            row.get("cost"),
            row.get("currency"),
        ),
    ).fetchone()
    return int(inserted["id"])


def insert_llm_usage(row: dict) -> None:
    """Insert one structured usage event row in its own transaction."""
    with get_connection() as connection:
        insert_llm_usage_row(connection, row)


def summarize_llm_usage(purpose: Optional[str] = None) -> Dict[str, int]:
    """Aggregate token totals, optionally limited to one purpose."""
    sql = (
        "SELECT count(*) AS calls, "
        "COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens, "
        "COALESCE(SUM(completion_tokens), 0) AS completion_tokens "
        "FROM llm_usage_events"
    )
    params: tuple = ()
    if purpose:
        sql += " WHERE purpose = %s"
        params = (purpose,)
    with get_connection() as connection:
        row = connection.execute(sql, params).fetchone()
    return {
        "calls": int(row["calls"]),
        "prompt_tokens": int(row["prompt_tokens"]),
        "completion_tokens": int(row["completion_tokens"]),
    }


class Database:
    """PostgreSQL data access layer preserving the original method signatures."""

    # Point library: one JSONB row per user in point_libraries.
    @staticmethod
    def load_point_library(user_id: str) -> Optional[dict]:
        validate_user_id(user_id)
        return _load_json_document("point_libraries", "user_id", user_id)

    @staticmethod
    def save_point_library(user_id: str, data: dict) -> None:
        validate_user_id(user_id)
        _upsert_json_document("point_libraries", "user_id", user_id, data)

    @staticmethod
    def backup_point_library(user_id: str) -> Optional[str]:
        encoded = _encoded_user_id(user_id)
        try:
            with get_connection() as connection:
                row = connection.execute(
                    "SELECT data FROM point_libraries WHERE user_id = %s",
                    (user_id,),
                ).fetchone()
                if row is None:
                    return None
                data = row["data"]
                stamp = _backup_stamp()
                base = f"{encoded}-{stamp}"
                candidates = [f"{base}.json"] + [
                    f"{base}-{n}.json" for n in range(2, 6)
                ]
                for name in candidates:
                    inserted = connection.execute(
                        "INSERT INTO point_library_backups (user_id, name, data) "
                        "VALUES (%s, %s, %s) "
                        "ON CONFLICT (name) DO NOTHING RETURNING name",
                        (user_id, name, jsonb(data)),
                    ).fetchone()
                    if inserted is not None:
                        return name
                raise OSError("point library backup name exhausted")
        except PointLibraryException:
            raise
        except OSError:
            raise
        except Exception as exc:
            raise OSError(str(exc)) from exc

    @staticmethod
    def delete_point_library(user_id: str) -> bool:
        validate_user_id(user_id)
        return _delete_json_document("point_libraries", "user_id", user_id)

    # Resume snapshots: one JSONB row per user in resume_snapshots.
    @staticmethod
    def load_resumes(user_id: str) -> Optional[dict]:
        validate_user_id(user_id)
        return _load_json_document("resume_snapshots", "user_id", user_id)

    @staticmethod
    def save_resumes(user_id: str, data: dict) -> None:
        validate_user_id(user_id)
        _upsert_json_document("resume_snapshots", "user_id", user_id, data)

    @staticmethod
    def delete_resumes(user_id: str) -> bool:
        validate_user_id(user_id)
        return _delete_json_document("resume_snapshots", "user_id", user_id)

    # Profiles: one JSONB document per user in user_profiles.
    @staticmethod
    async def get_all_profiles() -> List[dict]:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT user_id FROM user_profiles ORDER BY user_id"
            ).fetchall()
        return [{"user_id": row["user_id"]} for row in rows]

    @staticmethod
    async def get_profile(user_id: str) -> Optional[dict]:
        validate_user_id(user_id)
        return _load_json_document("user_profiles", "user_id", user_id)

    @staticmethod
    async def create_or_update_profile(user_id: str, profile_data: dict) -> bool:
        validate_user_id(user_id)
        _upsert_json_document(
            "user_profiles", "user_id", user_id, {"user_id": user_id, **profile_data}
        )
        return True

    @staticmethod
    def store_profile_document(user_id: str, document: dict) -> bool:
        """Store a profile document exactly as supplied (seed/tests helpers)."""
        validate_user_id(user_id)
        _upsert_json_document("user_profiles", "user_id", user_id, document)
        return True

    @staticmethod
    async def delete_user(user_id: str) -> bool:
        try:
            validate_user_id(user_id)
        except PointLibraryException:
            logger.warning("delete_user ignored invalid user id: %r", user_id)
            return True
        logger.info("delete_user called for %s", user_id)

        try:
            _delete_json_document("user_profiles", "user_id", user_id)
        except Exception as exc:
            logger.error(
                "Error deleting profile for %s: %s", user_id, type(exc).__name__
            )

        try:
            Database.delete_point_library(user_id)
        except Exception as exc:
            logger.error(
                "Error deleting point library for %s: %s",
                user_id,
                type(exc).__name__,
            )

        try:
            Database.delete_resumes(user_id)
        except Exception as exc:
            logger.error(
                "Error deleting resumes for %s: %s", user_id, type(exc).__name__
            )

        return True

    @staticmethod
    async def get_chat_session(session_id: str) -> Optional[dict]:
        return _load_json_document("chat_sessions", "session_id", session_id)

    @staticmethod
    async def save_chat_session(session_id: str, session_data: dict) -> bool:
        _upsert_json_document("chat_sessions", "session_id", session_id, session_data)
        return True

    @staticmethod
    def summarize_llm_usage(purpose: Optional[str] = None) -> Dict[str, int]:
        return summarize_llm_usage(purpose)
