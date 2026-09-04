# Task Plan: Fix localhost:8501 Streamlit WebSocket "enable JavaScript" Issue

Round 3 — Re-fix dashboard access bug. Workaround `127.0.0.1` sudah ada di entrypoint comment tapi tidak menyelesaikan root cause.

## Goal
Resolve Streamlit dashboard di localhost:8501 agar WebSocket connect tanpa user harus manual ganti ke `127.0.0.1`. WebSocket keep-alive dropped oleh wslrelay saat Docker port mapping bind ke `0.0.0.0` (IPv6 race di Windows + Docker Desktop WSL2 backend).

## Next Step
Patch docker-compose.yml: ganti `"8501:8501"` jadi `"127.0.0.1:8501:8501"` (IPv4-only host binding). Rebuild + recreate. Test akses via `localhost:8501` di browser logikanya tetap kena race — fix tambahan: tambah `extra_hosts` IPv6 disable atau pakai `network_mode: host`. Eval satu-satu, jangan asal patch semua sekaligus.

## Current Phase
Phase 1 — Trial & Verify

## Phases

### Phase 1: Diagnosis (sudah selesai sebelum planning)
- [x] Identifikasi root cause: docker-compose port mapping `0.0.0.0:8501` + Windows dual-stack `::1` race
- [x] Cek container logs: semua sehat
- [x] Cek curl response: HTML+JS+CSS semua 200 OK
- [x] Baca scripts/docker-entrypoint.sh: workaround 127.0.0.1 sudah ada

### Phase 2: Apply Fixes (satu per satu, verify tiap step)
- [x] Fix A: `127.0.0.1:8501:8501` IPv4-only host binding → recreate wa-bulk → verified ports
- [x] Fix C: update entrypoint comment dokumentasi
- [ ] Fix B: `network_mode: host` (held in reserve, skip jika Fix A cukup)

### Phase 3: Verification
- [x] `curl -4 -s http://localhost:8501/_stcore/health` → "ok"
- [x] `docker logs wa-bulk` → no WS errors
- [ ] Browser headless check (blocked — Camofox down, no Playwright, butuh user verify manual)

### Phase 4: Documentation
- [x] Update `scripts/docker-entrypoint.sh` comment (workaround sudah fix di compose)
- [x] Tambah notes di `progress_projek.md` Round 3
- [x] Tambah notes di `Hermes-Knowledge/projects/WA-Bulk.md` Known Issues

## Key Questions
1. Q1: Apakah `127.0.0.1:8501:8501` cukup resolve Windows dual-stack race? Atau perlu juga IPv6 disable di WSL?
2. Q2: `network_mode: host` lebih reliable tapi hilangkan port isolation — worth it untuk single-container app ini?

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Trial satu-satu | Jangan patch 3 hal sekaligus — kalau rusak susah pinpoint |
| IPv4-only host binding lebih dulu | Paling minimal-invasive, cocok single-host dev |
| Jangan ubah Streamlit config | `--server.address=0.0.0.0` sudah benar di dalam container |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| (akan diisi jika ada) | | |

## Notes
- Browser user saat ini sudah lihat "304 enable JavaScript" → WebSocket gagal bootstrap
- Streamlit 1.x pakai WebSocket di `/_stcore/stream` — Tornado handle upgrade
- Comment di entrypoint:32 sudah confirm "wslrelay bug drop keep-alive HTTP & WebSocket" kalau akses via `localhost` di Windows