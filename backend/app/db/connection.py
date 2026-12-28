"""PostgreSQL connection pool and psycopg wrappers.

This is the only module allowed to import ``psycopg`` / ``psycopg_pool``.
Importing this module never opens a connection.
"""

from contextlib import contextmanager
import logging
import threading
from typing import Any, Iterator, Optional

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool, PoolTimeout

from app.config import settings

logger = logging.getLogger(__name__)

_POOL_MIN_SIZE = 1
_POOL_MAX_SIZE = 10
_POOL_OPEN_TIMEOUT_SECONDS = 10
_ACQUIRE_TIMEOUT_SECONDS = 10
_CONNECT_TIMEOUT_SECONDS = 5

_MISSING_URL_MESSAGE = (
    "FLUXCV_DATABASE_URL is not set; configure a PostgreSQL connection string"
)
_UNREACHABLE_MESSAGE = (
    "PostgreSQL is not reachable; check FLUXCV_DATABASE_URL and database availability"
)

_pool: Optional[ConnectionPool] = None
_pool_lock = threading.Lock()


def _database_url() -> str:
    url = getattr(settings, "fluxcv_database_url", None)
    if not url:
        raise RuntimeError(_MISSING_URL_MESSAGE)
    return url


def _get_pool() -> ConnectionPool:
    global _pool
    if _pool is not None:
        return _pool
    with _pool_lock:
        if _pool is None:
            url = _database_url()
            pool: Optional[ConnectionPool] = None
            try:
                pool = ConnectionPool(
                    conninfo=url,
                    min_size=_POOL_MIN_SIZE,
                    max_size=_POOL_MAX_SIZE,
                    open=False,
                    kwargs={
                        "row_factory": dict_row,
                        "connect_timeout": _CONNECT_TIMEOUT_SECONDS,
                    },
                )
                pool.open(wait=True, timeout=_POOL_OPEN_TIMEOUT_SECONDS)
            except Exception as exc:
                if pool is not None:
                    pool.close()
                raise RuntimeError(_UNREACHABLE_MESSAGE) from exc
            _pool = pool
    return _pool


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    """Yield a pooled connection inside a transaction (commit or rollback)."""
    pool = _get_pool()
    try:
        connection = pool.getconn(timeout=_ACQUIRE_TIMEOUT_SECONDS)
    except (PoolTimeout, psycopg.OperationalError) as exc:
        raise RuntimeError(_UNREACHABLE_MESSAGE) from exc
    try:
        with connection.transaction():
            yield connection
    finally:
        pool.putconn(connection)


def close_database() -> None:
    """Close the process-wide pool and clear it so the next call rebuilds it."""
    global _pool
    with _pool_lock:
        pool = _pool
        _pool = None
    if pool is not None:
        pool.close()
        logger.info("PostgreSQL pool closed")


def unique_violation_constraint(exc: BaseException) -> Optional[str]:
    """Return the violated constraint name for a unique violation, else None."""
    if not isinstance(exc, UniqueViolation):
        return None
    diagnostics = getattr(exc, "diag", None)
    if diagnostics is None:
        return None
    return getattr(diagnostics, "constraint_name", None)


def jsonb(value: Any) -> Jsonb:
    """Wrap a Python value for a JSONB parameter without importing psycopg elsewhere."""
    return Jsonb(value)
