#!/usr/bin/env bash
# Restore a PostgreSQL dump produced by tools/backup-db.sh into an empty
# target database.
#
# Usage: tools/restore-db.sh <DUMP> <TARGET_URL>
#
# Safety rules:
# - <DUMP> and <DUMP>.sha256 must exist and match before any database
#   connection is attempted;
# - the target database must exist and its public schema must contain no
#   tables;
# - restore runs in a single transaction with --exit-on-error, so a failed
#   restore leaves the target unchanged;
# - errors never print the target URL or password.

set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: tools/restore-db.sh <DUMP> <TARGET_URL>" >&2
  exit 2
fi

DUMP="$1"
TARGET_URL="$2"
DUMP_NAME="${DUMP##*/}"
CHECKSUM_FILE="$DUMP.sha256"
PSQL_BIN="${PSQL:-psql}"
PG_RESTORE_BIN="${PG_RESTORE:-pg_restore}"

if [ ! -f "$DUMP" ]; then
  echo "restore-db: dump not found" >&2
  exit 1
fi
if [ ! -f "$CHECKSUM_FILE" ]; then
  echo "restore-db: checksum file not found" >&2
  exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
  SHA_TOOL="sha256sum"
elif command -v shasum >/dev/null 2>&1; then
  SHA_TOOL="shasum"
elif command -v openssl >/dev/null 2>&1; then
  SHA_TOOL="openssl"
else
  echo "restore-db: sha256 tool not found" >&2
  exit 1
fi

sha256_hex() {
  case "$SHA_TOOL" in
    sha256sum)
      sha256sum "$1" | awk '{print $1}'
      ;;
    shasum)
      shasum -a 256 "$1" | awk '{print $1}'
      ;;
    openssl)
      openssl dgst -sha256 "$1" | awk '{print $NF}'
      ;;
  esac
}

if ! ACTUAL="$(sha256_hex "$DUMP")"; then
  echo "restore-db: sha256 failed" >&2
  exit 1
fi
if ! EXPECTED="$(awk 'NR==1 {print $1}' "$CHECKSUM_FILE" 2>/dev/null)"; then
  echo "restore-db: checksum mismatch" >&2
  exit 1
fi
if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "restore-db: checksum mismatch" >&2
  exit 1
fi

if ! command -v "$PSQL_BIN" >/dev/null 2>&1; then
  echo "restore-db: psql not found" >&2
  exit 1
fi
if ! command -v "$PG_RESTORE_BIN" >/dev/null 2>&1; then
  echo "restore-db: pg_restore not found" >&2
  exit 1
fi

if ! TABLE_COUNT="$("$PSQL_BIN" "$TARGET_URL" -X -v ON_ERROR_STOP=1 -Atc \
  "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'" 2>/dev/null)"; then
  echo "restore-db: target check failed" >&2
  exit 1
fi
TABLE_COUNT="${TABLE_COUNT//$'\r'/}"
if [ "$TABLE_COUNT" != "0" ]; then
  echo "restore-db: target database is not empty" >&2
  exit 1
fi

if ! "$PG_RESTORE_BIN" --no-owner --no-privileges --single-transaction \
  --exit-on-error -d "$TARGET_URL" "$DUMP" >/dev/null 2>&1; then
  echo "restore-db: pg_restore failed" >&2
  exit 1
fi

echo "restored $DUMP_NAME"
