#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required to run social-ops-agent." >&2
  exit 1
fi

IS_DEMO=0
for arg in "$@"; do
  case "$arg" in
    --demo|--demo-profile|--demo-profile=*)
      IS_DEMO=1
      break
      ;;
  esac
done

if [ "$IS_DEMO" -eq 0 ] && [ ! -f "config/accounts.local.yaml" ] && [ -f "config/accounts.example.yaml" ]; then
  cp "config/accounts.example.yaml" "config/accounts.local.yaml"
  echo "[setup] Initialized gitignored config/accounts.local.yaml from template."
fi

echo "============================================================"
echo "  Social Ops Agent · Web Operations Workbench"
if [ "$IS_DEMO" -eq 1 ]; then
  echo "  Mode: Read-Only Client Demo (--demo)"
else
  echo "  Mode: Local Workbench (http://127.0.0.1:8787)"
fi
echo "============================================================"

exec python3 core/agent_cli.py serve "$@"
