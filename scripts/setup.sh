#!/bin/bash
set -e
echo "ℹ️  WA-Bulk setup — cek prasyarat..."

# Docker running?
if ! docker ps >/dev/null 2>&1; then
  echo "❌ Docker belum running. Start Docker dulu."
  exit 1
fi
echo "✅ Docker running"

# .env
if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    cp .env.example .env
    echo "⚠️  .env di-copy dari .env.example — edit OPENWA_API_TOKEN & OPENWA_SESSION_ID dulu, lalu run lagi."
    exit 0
  else
    echo "❌ .env & .env.example tidak ada"; exit 1
  fi
fi
echo "✅ .env ada"

echo "ℹ️  Build image..."
docker compose build
echo "✅ Build ok"

echo "ℹ️  Start container..."
docker compose up -d
echo "✅ Container Up"

echo "ℹ️  Tunggu 12s..."
sleep 12
if curl -sf http://localhost:8502/health >/dev/null; then
  echo "✅ Webhook http://localhost:8502/health → ok"
else
  echo "⚠️  Webhook belum ok — cek docker logs wa-bulk"
fi
if curl -sf -o /dev/null -w "%{http_code}" http://localhost:8501 | grep -q 200; then
  echo "✅ Streamlit http://localhost:8501 → 200"
else
  echo "⚠️  Streamlit belum terjangkau"
fi
echo "--- logs ---"
docker logs wa-bulk --tail 30
echo ""
echo "✅ Selesai. Buka http://localhost:8501"
