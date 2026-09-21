#!/usr/bin/env bash
# Helper to diagnose/setup local webhook connectivity
# Use when OpenWA can't reach WA-Bulk on local dev

set -euo pipefail
cd "$(dirname "$0")/.."

BASE="${OPENWA_BASE_URL:-http://localhost:2785}"
HOOK="${WEBHOOK_PUBLIC_URL:-http://localhost:8502/webhook/openwa}"

echo "=== WA-Bulk Webhook Setup Helper ==="
echo "WA-Bulk container port 8502 exposed on host: 127.0.0.1:8502"
echo

# 1. Check WA-Bulk health
echo "1️⃣  Test WA-Bulk internal health:"
if curl -sf http://127.0.0.1:8502/health > /dev/null; then
    echo "   ✅ WA-Bulk health OK (127.0.0.1:8502)"
    HEALTH_OK=1
else
    echo "   ❌ WA-Bulk health FAIL. Is 'wa-bulk' container running?"
    echo "      docker compose ps"
    HEALTH_OK=0
fi
echo

# 2. Suggest correct WEBHOOK_PUBLIC_URL for OpenWA
echo "2️⃣  Webhook URL recommendation:"
echo "   Your OpenWA container needs to reach WA-Bulk via:"

HOSTNAME="$(hostname)"
if command -v docker &> /dev/null && docker info &> /dev/null; then
    if [[ "$(uname)" == "Linux" && "$HOSTNAME" == "host.docker.internal" ]]; then
        # Rare edge case, fallback to loopback
        echo "   • http://127.0.0.1:8502/webhook/openwa"
    else
        # macOS/Windows Docker Desktop
        echo "   • http://host.docker.internal:8502/webhook/openwa"
    fi
else
    # Direct non-container dev
    echo "   • http://localhost:8502/webhook/openwa"
fi

echo
echo "3️⃣  Current .env configuration:"
echo "   WEBHOOK_PUBLIC_URL=$HOOK"

echo
if [[ "$HEALTH_OK" == "1" ]]; then
    echo "✅ Setup looks good. Just ensure .env matches one of the URLs above."
else
    echo "⚠️  Fix container health first (docker compose up -d)"
fi
