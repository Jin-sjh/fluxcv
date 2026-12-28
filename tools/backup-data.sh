#!/usr/bin/env bash
# Back up a fluxCV data directory (DATA_DIR) into a timestamped tar.gz archive
# with a SHA-256 checksum file.
#
# Usage: tools/backup-data.sh [DATA_DIR] [BACKUP_DIR]
#   DATA_DIR    defaults to <repo>/backend/data
#   BACKUP_DIR  defaults to <repo>/backups
#
# The archive contains only the contents of DATA_DIR. Environment files
# (.env*), temporary files and .git metadata are excluded.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

DATA_DIR="${1:-$REPO_ROOT/backend/data}"
BACKUP_DIR="${2:-$REPO_ROOT/backups}"

if [ ! -d "$DATA_DIR" ]; then
  echo "backup-data: data directory not found: $DATA_DIR" >&2
  exit 1
fi

if [ -z "$(find "$DATA_DIR" -mindepth 1 -print -quit 2>/dev/null)" ]; then
  echo "backup-data: data directory is empty: $DATA_DIR" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ARCHIVE_NAME="fluxcv-data-$STAMP.tar.gz"
ARCHIVE_PATH="$BACKUP_DIR/$ARCHIVE_NAME"
TMP_PATH="$ARCHIVE_PATH.tmp.$$"
TMP_CHECKSUM="$ARCHIVE_PATH.sha256.tmp.$$"
trap 'rm -f "$TMP_PATH" "$TMP_CHECKSUM"' EXIT
trap 'rm -f "$TMP_PATH" "$TMP_CHECKSUM"; exit 130' INT TERM

if [ -e "$ARCHIVE_PATH" ]; then
  echo "backup-data: archive already exists: $ARCHIVE_PATH" >&2
  exit 1
fi

tar -C "$DATA_DIR" \
  --exclude='./.env' \
  --exclude='./.env.*' \
  --exclude='.env' \
  --exclude='.env.*' \
  --exclude='*.tmp' \
  --exclude='.git' \
  --exclude='./.git' \
  --exclude='.git/*' \
  --exclude='./.git/*' \
  -czf "$TMP_PATH" .

sha256_hex() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  elif command -v openssl >/dev/null 2>&1; then
    openssl dgst -sha256 "$1" | awk '{print $NF}'
  else
    echo "backup-data: no SHA-256 tool found (need sha256sum, shasum or openssl)" >&2
    return 1
  fi
}

HASH="$(sha256_hex "$TMP_PATH")"
printf '%s  %s\n' "$HASH" "$ARCHIVE_NAME" > "$TMP_CHECKSUM"
mv "$TMP_PATH" "$ARCHIVE_PATH"
# Publish the archive/checksum pair together: if the checksum rename fails,
# remove the archive so no half pair is left behind.
if ! mv "$TMP_CHECKSUM" "$ARCHIVE_PATH.sha256"; then
  rm -f "$ARCHIVE_PATH"
  echo "backup-data: failed to write checksum file; removed archive" >&2
  exit 1
fi
trap - EXIT INT TERM

echo "archive:  $ARCHIVE_PATH"
echo "checksum: $ARCHIVE_PATH.sha256"
