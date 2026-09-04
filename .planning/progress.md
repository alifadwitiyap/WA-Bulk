# Progress: WA-Bulk Round 3 — Dashboard WebSocket Fix

## Session: Round 3 — 2026-09-04 13:45 WIB

**Goal:** Fix `http://localhost:8501` stuck "enable JavaScript" tanpa user harus pakai `127.0.0.1` workaround.

**Root cause (confirmed):** Windows dual-stack `::1` race + WSL2 `wslrelay` drops WebSocket keep-alive when Docker ports bind to `0.0.0.0`.

**Fix applied:**
- `docker-compose.yml`: `8501:8501` → `127.0.0.1:8501:8501` (also 8502)
- `scripts/docker-entrypoint.sh`: updated comment

**Verification:**
- Container recreated: 3dfd3936e4a1
- `docker inspect` ports confirmed: `127.0.0.1:8501-8502->8501-8502/tcp`
- `curl -4` ke `/`, `/_stcore/health`, JS, CSS semua 200 OK
- Container logs: zero error, worker + webhook aktif, auto-session-check tiap 15s sukses
- Tidak ada WebSocket error di logs

**Belum diverifikasi (browser-side, butuh user):**
- User harus buka `http://localhost:8501` di browser, cek tidak muncul "enable JavaScript" lagi
- Kalau masih muncul: Ctrl+Shift+R (Hard Reload) + clear cookies untuk localhost

**Files touched:**
- D:\project\WA-Bulk\docker-compose.yml (patched)
- D:\project\WA-Bulk\docker-compose.yml.bak-r3 (backup)
- D:\project\WA-Bulk\scripts\docker-entrypoint.sh (comment update)
- D:\project\WA-Bulk\.planning\task_plan.md (Round 3 plan)
- D:\project\WA-Bulk\.planning\findings.md (analysis)

**Container status:**
- wa-bulk: healthy, ports 127.0.0.1:8501,8502
- openwa-api: healthy, port 127.0.0.1:2785
- openwa-docker-proxy: healthy

## Previous rounds summary
- Round 1 (E1–E13): bootstrap → deployment, semua epics selesai, 50 tests passed
- Round 2: WH + guard bypass fix + UX polish (OFF Time label, Resume disabled, Lihat button)
- Round 3 (this): dashboard WebSocket fix via IPv4-only host binding