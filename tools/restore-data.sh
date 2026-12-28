#!/usr/bin/env bash
# Restore a fluxCV data archive produced by tools/backup-data.sh.
#
# Usage: tools/restore-data.sh <ARCHIVE> <TARGET_DIR>
#
# Safety rules:
# - when <ARCHIVE>.sha256 exists, the archive hash is verified first;
# - a target directory that exists and is not empty is refused (never overwritten);
# - archive entries with absolute paths or '..' segments are refused;
# - only regular files and directories are accepted (links/specials are refused).
#
# Stop the backend before restoring.

set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "usage: tools/restore-data.sh <ARCHIVE> <TARGET_DIR>" >&2
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

ARCHIVE="$1"
TARGET_DIR="${2:-$REPO_ROOT/backend/data}"

if [ ! -f "$ARCHIVE" ]; then
  echo "restore-data: archive not found: $ARCHIVE" >&2
  exit 1
fi

sha256_hex() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  elif command -v openssl >/dev/null 2>&1; then
    openssl dgst -sha256 "$1" | awk '{print $NF}'
  else
    echo "restore-data: no SHA-256 tool found (need sha256sum, shasum or openssl)" >&2
    return 1
  fi
}

CHECKSUMS="$ARCHIVE.sha256"
if [ -f "$CHECKSUMS" ]; then
  EXPECTED="$(awk 'NR==1 {print $1}' "$CHECKSUMS")"
  ACTUAL="$(sha256_hex "$ARCHIVE")"
  if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "restore-data: checksum mismatch for $ARCHIVE" >&2
    echo "  expected: $EXPECTED" >&2
    echo "  actual:   $ACTUAL" >&2
    exit 1
  fi
  echo "checksum: OK"
else
  echo "restore-data: warning: no checksum file ($CHECKSUMS); skipping verification" >&2
fi

if ! tar -tzf "$ARCHIVE" >/dev/null 2>&1; then
  echo "restore-data: archive is not a readable tar.gz: $ARCHIVE" >&2
  exit 1
fi

if tar -tzf "$ARCHIVE" | grep -Eq '(^/|^[A-Za-z]:|(^|/)\.\.(/|$))'; then
  echo "restore-data: archive contains unsafe paths (absolute or ..); refusing" >&2
  exit 1
fi

# tar -tv lines start with the entry type: '-' regular file, 'd' directory.
# Symlinks ('l'), hard links ('h'), devices, fifos and other types are refused.
if tar -tvzf "$ARCHIVE" | grep -Eq '^[^d-]'; then
  echo "restore-data: archive contains links or special entries; refusing" >&2
  exit 1
fi

if [ -e "$TARGET_DIR" ]; then
  if [ ! -d "$TARGET_DIR" ]; then
    echo "restore-data: target exists and is not a directory: $TARGET_DIR" >&2
    exit 1
  fi
  if [ -n "$(find "$TARGET_DIR" -mindepth 1 -print -quit 2>/dev/null)" ]; then
    echo "restore-data: target directory is not empty; refusing to overwrite: $TARGET_DIR" >&2
    exit 1
  fi
else
  mkdir -p "$TARGET_DIR"
fi

tar -xzf "$ARCHIVE" -C "$TARGET_DIR" --no-same-owner --no-same-permissions
echo "restored: $TARGET_DIR"
