#!/bin/bash
set -e

# WA-Bulk docker entrypoint: start webhook + worker in background, streamlit in foreground.
# Why: satu container, 3 proses — paling simpel tanpa supervisord.

echo "[entrypoint] Starting WA-Bulk..."

# Pastikan data/logs ada (volume mount bisa kosong)
mkdir -p data logs

# Trap SIGTERM/SIGINT untuk graceful shutdown
trap 'echo "[entrypoint] Shutting down..."; kill $WEBHOOK_PID $WORKER_PID 2>/dev/null || true; wait $WEBHOOK_PID $WORKER_PID 2>/dev/null || true; exit 0' TERM INT

# 1) Webhook server (port dari WEBHOOK_PORT env, default 8502)
echo "[entrypoint] Starting webhook server..."
python -m src.webhook.server &
WEBHOOK_PID=$!
echo "[entrypoint] webhook pid=$WEBHOOK_PID"

# 2) Worker / scheduler
echo "[entrypoint] Starting worker..."
python -m src.scheduler.run_worker &
WORKER_PID=$!
echo "[entrypoint] worker pid=$WORKER_PID"

# 3) Streamlit dashboard (foreground — container lives as long as this)
# Catatan: address 0.0.0.0 listen di semua interface container. Browser Windows
# akses via localhost → resolve ke ::1 (IPv6) dulu → wslrelay bug drop keep-alive
# HTTP & WebSocket.
# Fix di docker-compose.yml: ports pakai "127.0.0.1:8501:8501" (IPv4-only host
# binding) supaya Windows resolve localhost ke 127.0.0.1 (IPv4) first dan tidak
# kena ::1 race. Workaround di browser: pakai http://127.0.0.1:8501.
# Round 3 Fix B tambahan: --server.enableWebsocketCompression=false CLI flag untuk
# pastikan disable WS permessage-deflate (Config di .streamlit/config.toml juga
# set, tapi CLI flag lebih reliable karena prioritas lebih tinggi).
# Kalau browser masih cached → Hard Reload (Ctrl+Shift+R) + clear site cookies.
echo "[entrypoint] Starting Streamlit on 0.0.0.0:8501 (use http://127.0.0.1:8501 from Windows browser)..."
# Round 3 debug: force unbuffered Python output supaya log muncul real-time
# di `docker logs` + set Streamlit logger ke root dengan level INFO.
export PYTHONUNBUFFERED=1
export STREAMLIT_LOG_LEVEL=info
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
exec python3 -u -m streamlit run app.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true --server.enableWebsocketCompression=false --server.enableCORS=false --server.enableXsrfProtection=false --browser.gatherUsageStats=false --logger.level=info
