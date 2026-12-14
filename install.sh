#!/usr/bin/env bash
# AGY-DeepSolve Installer Wrapper for Linux & macOS (delegates to cross-platform install.mjs)

set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if command -v node >/dev/null 2>&1; then
  exec node "$REPO_DIR/install.mjs" "$@"
fi

echo "Error: Node.js 18+ is required to run install.mjs. Install from https://nodejs.org/ and run: node \"$REPO_DIR/install.mjs\" --all" >&2
exit 1
