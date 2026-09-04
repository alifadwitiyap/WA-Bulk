# Findings: WA-Bulk Dashboard WebSocket Fix (Round 3)

## Symptom
- Browser `http://localhost:8501/` stuck "304 You need to enable JavaScript" (no actual 304, just visible `<noscript>` fallback)
- WebSocket never connects
- Server side 100% healthy: `curl /` → 200, `curl /_stcore/health` → "ok", JS+CSS bundles reachable
- Container logs: zero errors, worker + webhook happy

## Root Cause
Windows + Docker Desktop (WSL2 backend) dual-stack quirk:
1. Browser resolves `localhost` to `::1` (IPv6) first
2. Docker port mapping `0.0.0.0:8501->8501` race: WSL2 `wslrelay` mishandles the IPv6 path
3. WebSocket keep-alive dropped on the IPv6 path → Streamlit never bootstraps
4. User sees only `<noscript>` fallback because the React app never mounts

Additional contributor: Streamlit default `enableWebsocketCompression=true` (permessage-deflate) — frame drop lebih parah kalau ada intermediary proxy/relay yang tidak handle deflate stream.

Documented in `scripts/docker-entrypoint.sh` pre-Round 3 with a workaround note "use http://127.0.0.1:8501". Workaround works but requires user knowledge.

## Fix Applied: Round 3
**Fix A: IPv4-only host port binding**
- File: `docker-compose.yml`
- Change: `"8501:8501"` → `"127.0.0.1:8501:8501"` (same for 8502)
- Effect: Docker binds only to 127.0.0.1 on host → Windows resolves `localhost` to 127.0.0.1 (IPv4) directly, no ::1 race
- Verified: `docker inspect` shows `HostIp: "127.0.0.1"` for both ports; container healthy; curl returns 200

**Fix B: Disable WebSocket compression + mount config.toml**
- File 1: `.streamlit/config.toml` → `enableWebsocketCompression = false`
- File 2: `docker-compose.yml` → bind mount `./.streamlit:/app/.streamlit:ro`
- Rationale: Dockerfile tidak COPY `.streamlit/`, default compression ON di-drop frames oleh relay. Bind mount tanpa rebuild image.
- Verified: `docker exec wa-bulk cat /app/.streamlit/config.toml` shows `enableWebsocketCompression = false`

**Fix C: Documentation update**
- File: `scripts/docker-entrypoint.sh`
- Updated comment to reflect Fix A is now in compose (workaround still documented)

**Fix D attempt (reverted): `network_mode: host`**
- Tested: container up healthy, Streamlit start, BUT port 8501 NOT visible di Windows host netstat.
- Cause: Docker Desktop Windows dengan WSL2 backend tidak support `network_mode: host` (container di Hyper-V VM, host namespace = VM, bukan Windows host). Well-known limitation docker/for-win#197.
- Reverted to Fix A. Kept as known limitation di `docker-compose.yml.bak-r3b-host`.

## Verification Done
- [x] `curl -4 http://localhost:8501/` → 200 OK, HTML 1522 bytes
- [x] `curl -4 http://localhost:8501/_stcore/health` → "ok"
- [x] `curl -4 http://localhost:8501/static/js/index.CD8HuT3N.js` → 200, 7.1MB uncompressed
- [x] `curl -4 http://localhost:8501/static/css/index.C8X8rNzw.css` → 200, 30KB
- [x] `docker inspect wa-bulk` ports → 127.0.0.1 binding confirmed
- [x] Container health: healthy
- [x] Logs: no WS errors
- [x] Config visible in container: `enableWebsocketCompression = false`

## Verification NOT Done (blocked)
- Browser-side render check (no headless browser available locally; Camofox down; Playwright not installed; Edge not at standard paths)
- User must verify in their browser. If still stuck: Hard Reload (Ctrl+Shift+R) + clear site cookies for localhost:8501. Try private/incognito window for clean test.

## Fixes Held in Reserve
- **Disable IPv6 in WSL** (`netsh int ipv6 set global defaultcurhoplimit=64` — but system-wide change out of scope)
- **Use different port** (8503+) to bypass any port-specific relay bug
- **Add Caddy/nginx reverse proxy** on host that terminates WS and forwards to container
- **Run Streamlit on host directly** (without Docker) — outside compose setup

## Backup
- `docker-compose.yml.bak-r3` (pre-Round-3, `0.0.0.0:8501`)
- `docker-compose.yml.bak-r3b-host` (network_mode: host attempt, reverted)