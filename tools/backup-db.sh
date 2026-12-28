#!/usr/bin/env bash
# Back up the fluxCV PostgreSQL database into a custom-format dump archive
# with a SHA-256 checksum file.
#
# Usage: tools/backup-db.sh [BACKUP_DIR]
#   BACKUP_DIR  defaults to <repo>/backups
#
# Modes:
# - FLUXCV_DATABASE_URL non-empty: run pg_dump locally against that URL.
# - Otherwise: run pg_dump inside the Compose postgres service via
#   `docker compose exec -T postgres`.
#
# The script never prints the connection string or password, refuses to
# overwrite an existing archive/checksum pair, and removes temporary files on
# failure.

set -euo pipefail

if [ "$#" -gt 1 ]; then
  echo "usage: tools/backup-db.sh [BACKUP_DIR]" >&2
  exit 2
fi

DATABASE_URL="${FLUXCV_DATABASE_URL:-}"
PG_DUMP_BIN="${PG_DUMP:-pg_dump}"

if [ -n "$DATABASE_URL" ]; then
  MODE="url"
else
  if ! command -v docker >/dev/null 2>&1; then
    echo "backup-db: connection string not set and compose unavailable" >&2
    exit 1
  fi
  MODE="compose"
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKUP_DIR="${1:-$REPO_ROOT/backups}"

if ! STAMP="$(date -u +%Y%m%dT%H%M%SZ 2>/dev/null)"; then
  echo "backup-db: date failed" >&2
  exit 1
fi
if [ -z "$STAMP" ]; then
  echo "backup-db: date failed" >&2
  exit 1
fi

DUMP_NAME="fluxcv-db-$STAMP.dump"
ARCHIVE_PATH="$BACKUP_DIR/$DUMP_NAME"
CHECKSUM_PATH="$ARCHIVE_PATH.sha256"

if [ -e "$ARCHIVE_PATH" ] || [ -e "$CHECKSUM_PATH" ]; then
  echo "backup-db: archive already exists: $ARCHIVE_PATH" >&2
  exit 1
fi

if [ ! -d "$BACKUP_DIR" ]; then
  if ! mkdir -p "$BACKUP_DIR" 2>/dev/null; then
    echo "backup-db: cannot create backup directory: $BACKUP_DIR" >&2
    exit 1
  fi
fi

if [ "$MODE" = "url" ]; then
  if ! command -v "$PG_DUMP_BIN" >/dev/null 2>&1; then
    echo "backup-db: pg_dump failed" >&2
    exit 1
  fi
fi

if command -v sha256sum >/dev/null 2>&1; then
  SHA_TOOL="sha256sum"
elif command -v shasum >/dev/null 2>&1; then
  SHA_TOOL="shasum"
elif command -v openssl >/dev/null 2>&1; then
  SHA_TOOL="openssl"
else
  echo "backup-db: sha256 tool not found" >&2
  exit 1
fi

TMP_PATH="$ARCHIVE_PATH.tmp.$$"
TMP_CHECKSUM="$CHECKSUM_PATH.tmp.$$"

cleanup() {
  rm -f "$TMP_PATH" "$TMP_CHECKSUM" 2>/dev/null || true
}
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM

if [ "$MODE" = "url" ]; then
  if ! "$PG_DUMP_BIN" --format=custom --no-owner --no-privileges \
    --file "$TMP_PATH" "$DATABASE_URL" >/dev/null 2>&1; then
    echo "backup-db: pg_dump failed" >&2
    exit 1
  fi
else
  if ! (cd "$REPO_ROOT" && docker compose exec -T postgres sh -c \
    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges') \
    >"$TMP_PATH" 2>/dev/null; then
    echo "backup-db: pg_dump failed" >&2
    exit 1
  fi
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

if ! HASH="$(sha256_hex "$TMP_PATH")"; then
  echo "backup-db: sha256 failed" >&2
  exit 1
fi
if [ -z "$HASH" ]; then
  echo "backup-db: sha256 failed" >&2
  exit 1
fi

if ! printf '%s  %s\n' "$HASH" "$DUMP_NAME" >"$TMP_CHECKSUM" 2>/dev/null; then
  echo "backup-db: failed to write checksum file" >&2
  exit 1
fi

if ! mv "$TMP_PATH" "$ARCHIVE_PATH" 2>/dev/null; then
  echo "backup-db: failed to publish archive" >&2
  exit 1
fi
# Publish the archive/checksum pair together: if the checksum rename fails,
# remove the archive so no half pair is left behind.
if ! mv "$TMP_CHECKSUM" "$CHECKSUM_PATH" 2>/dev/null; then
  rm -f "$ARCHIVE_PATH" 2>/dev/null || true
  echo "backup-db: failed to write checksum file; removed archive" >&2
  exit 1
fi
trap - EXIT INT TERM

echo "archive:  $ARCHIVE_PATH"
echo "checksum: $CHECKSUM_PATH"
