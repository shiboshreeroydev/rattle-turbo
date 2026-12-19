#!/usr/bin/env bash
# Fetch pinned anthropics/rattle (100% same upstream) + apply Turbo overlay.
# Usage: ./bootstrap.sh [--profile rattle] [--dry-run]
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 not found (need 3.10+)"; exit 1; }
command -v git >/dev/null || { echo "git not found"; exit 1; }
exec python3 bootstrap.py "$@"
