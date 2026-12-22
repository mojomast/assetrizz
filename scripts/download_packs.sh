#!/usr/bin/env bash
# Thin wrapper around scripts/download_packs.py (see --help).
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$DIR/download_packs.py" "$@"
elif command -v python >/dev/null 2>&1; then
  exec python "$DIR/download_packs.py" "$@"
else
  echo "error: python3 is required" >&2
  exit 1
fi
