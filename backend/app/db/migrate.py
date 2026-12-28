"""CLI entry point: ``python -m app.db.migrate``."""

import sys

from app.db.connection import close_database
from app.db.migrations import apply_migrations


def _error_reason(exc: Exception) -> str:
    message = str(exc)
    if message.startswith("FLUXCV_DATABASE_URL is not set"):
        return "FLUXCV_DATABASE_URL is not set"
    if message.startswith("PostgreSQL is not reachable"):
        return "PostgreSQL is not reachable"
    if message.startswith("PostgreSQL migration failed"):
        return "PostgreSQL migration failed"
    return "unexpected error"


def main() -> int:
    try:
        version = apply_migrations()
    except Exception as exc:
        print(f"migrate failed: {_error_reason(exc)}", file=sys.stderr)
        return 1
    finally:
        close_database()
    print(f"schema version: {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
