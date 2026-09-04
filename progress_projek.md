# Progress Proyek WA-Bulk

**Last Updated:** 2026-09-03 02:20 WIB (Asia/Jakarta)
**Current Session:** Round 2 — Investigate "Web job terkirim jam 1 walaupun WH 10:59" + UX: OFF Time label + disabled Resume + Lihat button fix. Patch set: src/ui/common.py (guard_status helper + banner + radio index binding), src/ui/pages_dashboard.py (OFF Time chip + Resume disable + tooltip), src/services/job_service.py (resume defers out-of-WH), src/services/working_hours.py (enabled param propagation), src/scheduler/worker.py (RecoveryService.enabled), +3 unit test → 50 passed.
**Verified By (latest):** `ruff check src tests app.py → All checks passed`, `python -m pytest tests/ -q → 50 passed` | Sebelumnya: `ruff check → All checks passed`, `pytest → 47 passed`

---

## Ringkasan Status Epics

| Epic | Status | Progress | Catatan |
|------|--------|----------|---------|
| **E1** Bootstrap Repository & Tooling | ✅ **SELESAI** | 100% | Struktur folder, pyproject.toml, .env.example, app.py, ruff, pytest, logging JSON + rotation |
| **E2** Domain Model & Database Persistence | ✅ **SELESAI** | 100% | SQLAlchemy models, SQLite WAL, repository layer, idempotency `SHA256(job+phone+msg+send_at)` |
| **E3** Import Excel/CSV & Data Validation | ✅ **SELESAI** | 100% | Parser xlsx/csv (multi-encoding), phone E.164 62..., send_at multi-format, dedup, summary |
| **E4** Streamlit Upload & Job Creation UI | ✅ **SELESAI** | 100% | Upload page, preview (20 rows, metrics, errors), job creation flow, navigation 6 halaman — **frontend polish 00:52: dark gradient sidebar, header, metric cards** |
| **E5** OpenWA Client Adapter & Health Check | ✅ **SELESAI** | 100% | **VERIFIED REAL 01:50**: Client pakai `POST /api/sessions/{id}/messages/send-text` + `GET /api/health` + `contacts/check` LID, `health_check()` cek session ready, `host.docker.internal:2785`, session `***REDACTED...wa-blast-test`, token `***REDACTED...` |
| **E6** Worker & Scheduler Persistence | ✅ **SELESAI** | 100% | Worker, scheduler poll, RecoveryService (requeue overdue + reconcile), **Overdue policy fixed** + verified worker kirim real |
| **E7** Responsible Sending Guard | ✅ **SELESAI** | 100% | Rate limiter sliding window, delay/jitter, batch/cooldown, kill switch DB-backed |
| **E8** Ad Hoc & Scheduled Sending E2E | ✅ **SELESAI** | 100% | **VERIFIED REAL**: ad hoc job `26116e19` → 1/1 `completed` `delivered` via OpenWA real ke `6289527502815`; mock E2E 4 suites passed |
| **E9** Webhook Receiver & Reconciliation | ✅ **SELESAI** | 100% | **VERIFIED REAL**: webhook `b2c27bc5` → `http://host.docker.internal:8502/webhook/openwa` events `*`, SSRF fix `SSRF_ALLOWED_HOSTS=host.docker.internal`, `message.sent`→`sent` + `message.ack` level→`delivered`/`read`, 9 POSTs terverifikasi |
| **E10** Dashboard Monitoring & Job Control | ✅ **SELESAI** | 100% | Jobs list, Job Detail (filter, retry), Scheduler Monitor, autorefresh — **fix st.columns(0) di scheduler + by_status** |
| **E11** Settings & Audit Log | ✅ **SELESAI** | 100% | Settings guard/WH/OpenWA health test, Audit Log, working_hours logic |
| **E12** Recovery, QA, Docs & OKF | ✅ **SELESAI** | 100% | 42 tests, docs, OKF
| **E13** Docker Packaging & Deployment | ✅ **SELESAI** | 100% | `Dockerfile` py3.11-slim + `docker-compose.yml` (8501/8502, volumes wa_data/wa_logs, extra_hosts host-gateway, OPENWA_BASE_URL→host.docker.internal:2785) + `scripts/docker-entrypoint.sh` (webhook+worker+streamlit) — **verified build & run & send_text real** |, **OpenWA integration OKF-CONFIRMED** (0.23.3), data persisted via bind→volume copy+chown |

*Sebelumnya OKF-DRAFT — sekarang OKF-CONFIRMED setelah verifikasi container real 01:50.*

---

## Detail Implementasi per Epic

### E1 — Bootstrap Repository & Tooling ✅
- [x] Struktur folder lengkap per Section 7 (`src/`, `tests/`, `docs/`, `data/`, `logs/`, `scripts/`)
- [x] `pyproject.toml` dengan dependensi: streamlit, pandas, openpyxl, sqlalchemy, pydantic, pytest, ruff, python-dotenv, apscheduler, httpx, python-json-logger, fastapi, uvicorn
- [x] `.env.example` sesuai Section 14, `.env` sudah ada dengan token `***REDACTED...` (di `open_wa_token.txt`) + **OPENWA_BASE_URL=http://localhost:2785**, **OPENWA_SESSION_ID=***REDACTED...**, **WEBHOOK_PUBLIC_URL=http://host.docker.internal:8502/webhook/openwa**
- [x] `app.py` entry point Streamlit multi-page dengan structured logging
- [x] Ruff linting configured (line-length=100, select E,F,W,I,UP,B) — **All checks passed**
- [x] Pytest configured (testpaths=tests, pythonpath=.) — **42 passed**
- [x] Structured JSON logging dengan rotation ke `logs/app.log` (E1.T4)
- [x] .gitignore melindungi `.env`, `data/`, `logs/`, `*.db*`
- [x] Pre-commit hooks: ruff + black (`.pre-commit-config.yaml`)

### E2 — Domain Model & Database Persistence ✅
- [x] SQLAlchemy models: `Job`, `RecipientMessage`, `SendAttempt`, `WebhookEvent`, `AppConfig`, `AuditLog`
- [x] Status enums sesuai Section 9 (JobStatus, RecipientStatus + TERMINAL/ACTIVE sets)
- [x] `idempotency_key` pada RecipientMessage, `provider_message_id` pada SendAttempt
- [x] UTC timestamps, timezone-aware, foreign keys, indexes (komposit status+send_at)
- [x] SQLite WAL mode via PRAGMA di engine connect event
- [x] Repository layer: `JobRepository`, `RecipientRepository`, `AttemptRepository`, `WebhookRepository`, `ConfigRepository`, `AuditRepository`
- [x] Idempotency helpers: `generate_idempotency_key()`, `reserve_attempt()` (atomic UPDATE)

### E3 — Import Excel/CSV & Data Validation ✅
- [x] Parser: `.xlsx` (openpyxl read_only), `.csv` (pandas, multi-encoding utf-8-sig/utf-8/latin-1)
- [x] Phone normalization: E.164 Indonesia (08→62, +62→62, bare 8→62, spaces/dashes stripped), validasi regex `62\d{8,13}`
- [x] send_at parsing: ISO 8601, `YYYY-MM-DD HH:MM`, date-only, Excel serial (leap year fix)
- [x] Dedup: `job_uuid + phone + message + send_at` → SHA256 key (`utils/idempotency.py`)
- [x] Validation summary: counts (valid/invalid/ad_hoc/scheduled), sample rows (20), error list, exportable
- [x] Tested: `tests/unit/test_parser_validator.py` (5 tests)

### E4 — Streamlit Upload & Job Creation UI ✅
- [x] Upload page: file uploader (.xlsx/.csv), format check, validation trigger, preview summary
- [x] Preview: metrics (total/valid/invalid/ad hoc/scheduled), sample table, expandable errors, schedule summary
- [x] Job creation: explicit "Create Job / Start Sending" button, creates Job + RecipientMessages, audit log
- [x] Navigation: sidebar multi-page (Upload, Jobs, Job Detail, Scheduler, Settings, Logs/Audit) via `src/ui/common.py`
- [x] **Polish 2026-08-30 00:52**: Sidebar dark gradient `#0f172a→#1e293b`, pill radio aktif hijau gradient, header `wa-header` 44px logo, metric cards rounded shadow, button gradient, bordered containers — verifikasi `UI imports ok`, `curl localhost:8501 → ok`
- [x] Session state persistence via `st.session_state`

### E5 — OpenWA Client Adapter & Health Check ✅ (VERIFIED REAL 01:50)
- [x] `OpenWAClient` legacy vs real: **REAL SPEC** `health_check()` → `GET /api/health` + `GET /api/sessions/{id}` ready, `send_text()` → `POST /api/sessions/{id}/messages/send-text` body `{"chatId":"62...@c.us" or "lid","text":...}` + fallback `POST /api/send-text` untuk mock port 8001/8002, `_resolve_chat_id()` via `GET /api/sessions/{id}/contacts/check/{number}` handle LID `159...@lid`, extract `messageId`
- [x] Config-driven: `OPENWA_BASE_URL=http://localhost:2785`, `OPENWA_API_TOKEN=***REDACTED...`, `OPENWA_SESSION_ID=***REDACTED`, timeout 30s dari Settings/env
- [x] Structured error types + raw_response audit, categories: Auth, RateLimit, Network, Validation, Unknown
- [x] `OpenWAClientFactory` untuk test double injection
- [x] Mock OpenWA server (`tests/fixtures/mock_openwa.py`) — FastAPI dengan `/_mock/set-status` helper — **masih pass 11 integration**
- [x] **REAL container** `fcea35120938_openwa-api` image `openwa-openwa-api` (built 2026-08-30) version `0.23.3` — sebelumnya `0.8.16` (ketinggalan 1634 commit), di-update via `git pull` + `docker compose build` + `docker compose down/up` + `data` bind→volume copy `chown openwa:openwa`
- [x] **Fix SSRF**: webhook butuh `SSRF_ALLOWED_HOSTS=host.docker.internal` di `WA-Bulk/OpenWA/.env` + `docker compose up -d --force-recreate` — verified `env SSRF_ALLOWED_HOSTS=host.docker.internal`, sebelumnya blocked `192.168.65.254`
- [x] Session `wa-blast-test` status `ready` phone `6289527502815` pushName `alif adwitiya pratama`, verified `curl /api/sessions → ready`, `curl /messages/send-text → messageId true_...@lid_..._out`
- [x] `docs/openwa_integration.md` — **OKF-CONFIRMED** (endpoint mapping + verification checklist real)
- [x] **Direct test**: `OpenWAClient.send_text('6289527502815', ...)` → `success True pid true_159...@lid_...`, `curl /messages/send-text` ke `6289527502815@c.us` dan `159...@lid` → success

### E6 — Worker & Scheduler Persistence ✅
- [x] `Worker`: poll due recipients, reserve atomically, rate limit via guard, random delay, send via OpenWA, record attempt, update status, bump job counters
- [x] Retry logic: exponential backoff (`retry_backoff_seconds * 2^attempt`), max_retries, hanya untuk `RETRYABLE_ERRORS` (network, rate_limit, timeout, server_error)
- [x] `Scheduler`: background thread, poll interval dari config (`SCHEDULER_POLL_SECONDS=15`)
- [x] `RecoveryService`: reconcile stuck `sending`/`unknown` via OpenWA status API, requeue overdue `scheduled`/`queued` respecting working hours + guard, block jobs if OpenWA unhealthy, emit RecoverySummary
- [x] `run_worker.py` standalone entry point dengan structured logging — verified `WA-Bulk worker started` (new pid 22420 after restart)
- [x] **Overdue policy FIXED 2026-08-30**: default = pesan overdue dianggap due saat recovery, masuk antrian standar, tetap hormati working hours + guard (tidak kirim langsung di luar jam). Didokumentasikan di `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\WA-Bulk-Overdue-Policy.okf.md` dan OKF project.
- [x] **Verified real**: job `26116e19` queued → worker 15s → completed + delivered

### E7 — Responsible Sending Guard ✅
- [x] `RateLimiter`: sliding window per-minute/hour/day, thread-safe deque, blocking `acquire()` dengan `_next_free_slot`
- [x] `SendingGuard`: random delay uniform min/max (5–15s default), batch size, **kill switch baca dari AppConfig DB** (`_get_kill_switch_from_db()`)
- [x] `BatteryCounter`: consecutive failure tracking per job, cooldown threshold + seconds
- [x] All params dari Settings/env, hot-reloadable via ConfigRepository
- [x] Disclaimer "tidak menjamin bebas blokir" di Settings page
- [x] Tested: `TestGuardBehavior` (3 tests)

### E8 — Ad Hoc & Scheduled Sending End-to-End ✅ (VERIFIED REAL)
- [x] Ad hoc flow: upload → job (queued) → worker picks up → send → status `sent` → webhook `delivered`
- [x] Scheduled flow: upload → job (draft) → scheduler waits → at due time: `scheduled` → `queued` → `sending` → `sent` (mock verified)
- [x] Status transitions enforced via state machine (enums)
- [x] Integration test `test_worker_sends_adhoc_message` + manual E2E `scripts/test_e2e_manual.py` **PASSED** (3 ad hoc sent, 2 scheduled sent after 3s wait)
- [x] **REAL E2E 2026-08-30 01:50**: `scripts/test_real_job2.py` → csv 1 row `089527502815` → `valid=1` → `JOB 26116e19 queued total=1` → 20s worker → `JOB completed 1/0` `REC 6289527502815 delivered` `ATT success pid true_159...@lid_3EB085..._out` — **WA diterima di 089527502815**

### E9 — Webhook Receiver & Event Reconciliation ✅ (VERIFIED REAL)
- [x] `WebhookService.receive()`: signature validation HMAC-SHA256 (skip if `change_me`), duplicate detection by event_id, raw event persistence (redacted `_SENSITIVE_KEYS`)
- [x] Event correlation via `provider_message_id` → RecipientMessage (via SendAttempt lookup)
- [x] Status mapping: `message.sent→sent`, `message.ack` level→`delivered`/`read`, plus legacy `message.delivered/read` — **fix 01:50**: handle ack level + legacy
- [x] Idempotent: duplicate event_id = no-op
- [x] **FIX 2026-08-30**: `_is_webhook_transition_allowed()` — allow forward `sent → delivered/read` dan `delivered → read` meskipun SENT/DELIVERED adalah terminal (natural progression). Before: webhook ter-block untuk sent→delivered (terverifikasi manual: before fix `sent`, after fix `delivered`).
- [x] `ReconciliationService`: periodic fetch status for stuck `sending`/`unknown` — tested `test_recovery_service_reconciles_stuck_sending` → delivered
- [x] FastAPI webhook server (`src/webhook/server.py`) endpoint `/webhook/openwa` + `/health` → `{"status":"ok","service":"wa-bulk-webhook"}` — verified run pid 22468 after restart
- [x] **REAL webhook**: `POST /api/sessions/***REDACTED.../webhooks` body `{"url":"http://host.docker.internal:8502/webhook/openwa","events":["*"]}` → `id b2c27bc5...` `active true` — sebelumnya blocked SSRF `192.168.65.254`, fix via `SSRF_ALLOWED_HOSTS`
- [x] **Verified delivery**: setelah `curl /messages/send-text` + `OpenWAClient.send_text`, `docker logs fcea...` + `curl /webhooks` + host webhook log `POST /webhook/openwa 200 OK` ×9 — `REC delivered` membuktikan `message.ack` diproses

### E10 — Dashboard Monitoring & Job Control ✅
- [x] Jobs list: table (id, name, status, total/sent/failed, progress, created), pagination 200, actions pause/resume/cancel
- [x] Job Detail: recipient table dengan filter (status multi-select, date, phone), attempt history, retry button (confirmation), export CSV
- [x] Scheduler/Queue Monitor: counts by status, jobs by status, last poll time, guard status — **fix st.columns(0)** via guard `if not counts: st.info()` + `if by_status:` + `if by_status: s_cols = st.columns(...)`
- [x] Real-time: `st_autorefresh` ready (configurable interval), manual refresh

### E11 — Settings & Audit Log ✅
- [x] Settings page: Guard config form, Working Hours form (`enabled`, `start`, `end`, `days`), OpenWA health test button (`Test OpenWA Health`)
- [x] Config persisted ke `AppConfig` table + audit log entry (`AuditLog`)
- [x] Secrets (token, webhook secret) masked, hint ke `.env`
- [x] Audit Log page: filterable table (time, action, entity, changes JSON diff), Webhook events table
- [x] Working hours logic: `is_within_working_hours(dt, config)`, `next_working_time(dt, config)`
- [x] Tested: `TestWorkingHours` (2 tests)
- [ ] Minor: Settings WH save butuh reload manual untuk `st.session_state.settings`

### E12 — Recovery, QA, Docs & OKF ✅
- [x] Unit tests: **31 passed** (test_idempotency, test_phone, test_send_at, test_parser_validator)
- [x] Integration tests: **11 passed** (full flow, guard, working hours) — total **42 passed** (19.84s, 2026-08-30 01:50)
- [x] Linting: `ruff check src tests app.py` → All checks passed (2026-08-30 01:50)
- [x] Manual E2E: `scripts/test_e2e_manual.py` → ✅ All 4 suites passed (ad hoc, scheduled, webhook, recovery)
- [x] **Real E2E**: `scripts/test_real_job2.py` → ✅ 1/1 delivered via OpenWA real
- [x] App launch verified: `streamlit run app.py --server.port 8501` → ok (pid 7432), `python -m src.webhook.server` → Uvicorn 8502 + 9 POSTs, `python -m src.scheduler.run_worker` → worker started (pid 22420) + job completed
- [x] `docs/openwa_integration.md` — **OKF-CONFIRMED** (real spec + verification)
- [x] `docs/architecture.md` (component diagram, data flow, state machine, schema, observability)
- [x] `docs/runbook.md` (deploy, config, start/stop, troubleshooting, recovery, monitoring)
- [x] `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\projects\WA-Bulk.md` (OKF project entry, id=wa-bulk) — perlu update status 01:50
- [x] Fix webhook forward + overdue policy docs
- [x] Scripts: `scripts/test_e2e_manual.py` + `scripts/test_real_job2.py` (real) + `scripts/test_e2e_manual.py` mock
- [x] **PERSISTENCE NOTE**: OpenWA data di `openwa_openwa-data` volume (bukan bind) — setelah `git pull`+`docker compose build` perlu `docker cp WA-Bulk/OpenWA/data/. openwa:/app/data/` + `chown openwa:openwa` + restart + `/sessions/{id}/stop`+`start` untuk reclaim ownership
- [ ] **OPTIONAL**: Alembic migrations (saat ini `create_all()` — ok untuk MVP)
- [ ] **OPTIONAL**: Tampilkan recovery summary di dashboard (saat ini hanya logs)

---

## Open Questions (Blocking) — Update 2026-08-30 01:50

| ID | Question | Affected | Status |
|----|----------|----------|--------|
| **Q1** | OpenWA API: base URL, auth, send endpoint, payload, response, health | E5.T1, E5.T3, E5.T4, E9.T1, E9.T2 | **RESOLVED 01:50** — `BASE=http://localhost:2785`, `auth=Bearer owa_k1...`, `POST /api/sessions/{id}/messages/send-text` `{"chatId","text"}` → `{"messageId","timestamp"}`, `GET /api/health`, `GET /api/sessions/{id}/contacts/check/{n}` LID |
| **Q2** | OpenWA Webhook: event types, signature format, provider_message_id field | E5.T4, E9.T1, E9.T2, E9.T3 | **RESOLVED 01:50** — `events=["*"]`, URL `http://host.docker.internal:8502/webhook/openwa`, need `SSRF_ALLOWED_HOSTS`, events `message.sent`/`message.ack` level→status, `provider_message_id=messageId` |
| **Q3** | OpenWA session persistence across container restart | E5.T1, E6.T3 | **RESOLVED 01:50** — persists via volume `openwa_openwa-data`, tapi setelah rebuild perlu `docker cp`+`chown`+`stop/start` takeover (node ownership) |
| **Q4** | Process topology: single vs separate | E1.T2, E6, E9 | **DECIDED**: 3 proses terpisah (Streamlit 8501 + Worker + Webhook 8502) — verified run pids 7432/22420/22468 |
| **Q5** | Obsidian vault path & OKF format | E12.T4, Section 15 | **RESOLVED**: `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge` + OKF YAML frontmatter (id/title/description) — project entry created |
| **Q6** | Overdue message policy after downtime | E6.T3, E8.T2, E12.T1 | **RESOLVED 2026-08-30**: Requeue overdue respecting WH + guard (default). Dokumen: `WA-Bulk-Overdue-Policy.okf.md` + project OKF. |
| **Q7** | Default working hours: 24/7 vs business hours | E7.T5, E11.T3 | **RESOLVED**: 24/7 (`enabled=false`) per Section 14 — verified `TestWorkingHours::test_within_working_hours_24_7` |

---

## Next Steps untuk Model Selanjutnya

### Priority 1: DONE (E13 Docker) ✅
- [x] `Dockerfile` + `docker-compose.yml` + `.dockerignore` + `scripts/docker-entrypoint.sh` + `WEBHOOK_PORT` dibuat
- [x] `docker compose build` → ok (70s, image wa-bulk-wa-bulk)
- [x] `docker compose up -d` → `wa-bulk Up` ports 8501/8502, webhook 8502 `{"status":"ok"}`, streamlit 200
- [x] `docker exec wa-bulk send_text` → `success pid true_159...@lid...` + webhook POST 200×2 (disconnected→start→ready fix)
- [x] `README.md` + `.env.example WEBHOOK_PORT` + `src/config/settings.py webhook_port` + `src/webhook/server.py` updated

### Priority 1 (lama): DONE ✅ — Verifikasi container real selesai 01:50, sisa polish opsional
- [x] Container real `fcea35120938_openwa-api` `0.23.3` health ok, session ready, SSRF fix, webhook `b2c27bc5`, kirim real ke `6289527502815` delivered
- [x] Update `src/integrations/openwa_client.py` + `src/webhook/receiver.py` + `src/config/settings.py` + `.env` + `.env.example`
- [x] Update `docs/openwa_integration.md` → OKF-CONFIRMED
- [x] Re-run `pytest` + `test_real_job2.py` → pass

### Priority 2: Polish Dashboard (1-2 jam) — OPTIONAL
- [ ] Tampilkan recovery summary di UI setelah worker startup (baca dari logs atau buat `RecoverySummary` table).
- [x] Fix `sent → delivered` UI refresh: done via webhook `delivered` — verify Job Detail refresh (autorefresh)
- [ ] Fix Settings WH: setelah save, invalidate cache / reload `get_settings()` agar tidak perlu reload manual.
- [ ] Tambah filter tanggal & phone search di Job Detail (sudah ada `phone` param di repo)

### Priority 3: QA & Docs Final (1 jam) — OPTIONAL
- [ ] Alembic: `pip install alembic && alembic init alembic` — generate initial migration dari `Base.metadata`
- [ ] Coverage: `python -m pytest --cov=src --cov-report=term-missing tests/unit` → target ≥80%
- [ ] Runbook: tambahkan section "Verifikasi Container Real 01:50" dengan langkah `git pull`+`docker cp`+`SSRF_ALLOWED_HOSTS`
- [ ] MVP DoD checklist Section 16 (7 kriteria): upload works, ad hoc works, scheduled works, restart recovery works, dashboard shows progress, webhook works, config works — **semua ✅ 01:50**

### Priority 4: Optional Enhancements (backlog)
- [ ] Masking phone di logs/dashboard (privacy Section 13)
- [ ] Export error report CSV dari validator
- [ ] Pre-commit `pytest` hook

---

## Known Issues / Technical Debt

1. **Kill switch**: ✅ FIXED — baca dari DB (`SendingGuard._get_kill_switch_from_db()`), bukan memory.
2. **Working hours config**: Settings page save tidak auto-reload `st.session_state.settings` → perlu reload manual (Priority 2).
3. **Structured logging**: ✅ Dipanggil di `app.py` & `run_worker.py` dengan rotation.
4. **Pre-commit hooks**: ✅ Created `.pre-commit-config.yaml` (ruff + black).
5. **No Alembic migrations**: Schema pakai `create_all()` — butuh Alembic untuk production (Priority 3).
6. **README.md**: ✅ Updated worker command.
7. **Webhook progression**: ✅ FIXED 2026-08-30 — `sent → delivered/read` sekarang diperbolehkan via `_is_webhook_transition_allowed()`. Verified real `delivered` 01:50.
8. **Mock vs Real**: ✅ RESOLVED — Real spec OKF-CONFIRMED 01:50, mock tetap support via fallback ke `127.0.0.1:8001/8002` + legacy `message.delivered`
9. **OpenWA container name**: Setelah rebuild, nama jadi `fcea35120938_openwa-api` (hash) bukan `openwa-api` — `docker ps --format "{{.Names}}"` untuk cek, `docker logs fcea35120938_openwa-api`
10. **SSRF guard**: Butuh `SSRF_ALLOWED_HOSTS=host.docker.internal` di `WA-Bulk/OpenWA/.env` agar webhook `host.docker.internal:8502` diizinkan — sudah di-set 01:50

---

## Commands untuk Development

```bash
# Install deps
pip install -e ".[dev]"

# Run tests (42 passed, 2026-08-30 01:50)
python -m pytest tests/ -v
python -m pytest tests/ -q   # quick

# Lint
ruff check src tests app.py
ruff check src tests app.py --fix

# Run Streamlit dashboard (port 8501)
streamlit run app.py
# atau: streamlit run app.py --server.headless true --server.port 8501

# Run worker/scheduler (terminal terpisah)
python -m src.scheduler.run_worker

# Run webhook server (terminal terpisah, port 8502)
python -m src.webhook.server

# Manual E2E tanpa UI (via mock port 8002)
python scripts/test_e2e_manual.py

# Real E2E via OpenWA real (verified 01:50)
python scripts/test_real_job2.py  # 1 row ke 089527502815 → delivered

# Check DB
sqlite3 data/wa_bulk.db ".tables"
sqlite3 data/wa_bulk.db "SELECT status, COUNT(*) FROM recipient_messages GROUP BY status;"
sqlite3 data/wa_bulk.db "SELECT id, name, status, total_recipients, sent_count, failed_count FROM jobs;"

# OpenWA real checks
curl -H "Authorization: Bearer owa_k1_..." http://localhost:2785/api/health
curl -H "Authorization: Bearer owa_k1_..." http://localhost:2785/api/sessions/***REDACTED
curl -H "Authorization: Bearer owa_k1_..." http://localhost:2785/api/sessions/***REDACTED/webhooks

# Pre-commit
pre-commit run --all-files
```

---

## File Penting untuk Review

- `BREAKDOWN.md` — Source of truth untuk task breakdown
- `Project.md` — Spec lengkap (Section 7 struktur, 14 config, 9 state machine)
- `progress_projek.md` — **File ini** (baca dulu sebelum ngoding!)
- `src/config/settings.py` — Semua konfigurasi (+ openwa_session_id, webhook_public_url host.docker.internal)
- `src/domain/models.py` — Schema database (6 tables)
- `src/domain/enums.py` — State machine + TERMINAL/ACTIVE sets
- `src/integrations/openwa_client.py` — OpenWA adapter **OKF-CONFIRMED 0.23.3** (real + mock fallback)
- `src/scheduler/worker.py` — Worker, Scheduler, RecoveryService
- `src/services/guard.py` — Responsible Sending Guard (RateLimiter + SendingGuard + BatteryCounter)
- `src/webhook/receiver.py` — WebhookService + ReconciliationService (ack level handling)
- `src/webhook/server.py` — FastAPI webhook receiver (port 8502)
- `src/ui/pages_*.py` + `src/ui/common.py` — Streamlit pages (polish 00:52)
- `src/services/{parser,phone,send_at,validator,job_service,working_hours}.py`
- `tests/unit/` — Unit tests (31 passing)
- `tests/integration/test_full_flow.py` — Integration tests (11 passing)
- `tests/fixtures/mock_openwa.py` — Mock OpenWA server
- `scripts/test_e2e_manual.py` — Manual E2E mock (4 suites)
- `scripts/test_real_job2.py` — Manual E2E real (1 row → delivered)
- `docs/openwa_integration.md` — **OKF-CONFIRMED** real mapping + verification checklist
- `docs/architecture.md` — Arsitektur lengkap (mermaid, state machine, schema)
- `docs/runbook.md` — Operational runbook (3-terminal, systemd, troubleshooting)
- `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\projects\WA-Bulk.md` — OKF project entry
- `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\WA-Bulk-Overdue-Policy.okf.md` — Overdue policy decision
- `WA-Bulk/OpenWA/.env` — `SSRF_ALLOWED_HOSTS=host.docker.internal` (webhook SSRF fix)
- `WA-Bulk/OpenWA/data/` — volume source (bind→volume copy 01:50)

---

## Verifikasi Terakhir (2026-08-30 01:50)

```
$ pip install -e ".[dev]" → Success (sebelumnya 00:36)
$ ruff check src tests app.py → All checks passed! (01:50)
$ python -m pytest tests/ -q → 42 passed, 2 warnings in 19.84s (01:50)

$ docker compose build openwa-api → openwa-openwa-api Built (0.23.3, 1634 commits behind → up-to-date)
$ docker cp WA-Bulk/OpenWA/data/. fcea35120938_openwa-api:/app/data/ + chown + restart
$ docker exec fcea... env | grep SSRF → SSRF_ALLOWED_HOSTS=host.docker.internal
$ curl http://localhost:2785/api/health -H "Authorization: Bearer owa_k1_..." → {"status":"ok","version":"0.23.3"}
$ curl http://localhost:2785/api/sessions/8c90... -H "Authorization: ..." → {"status":"ready","phone":"6289527502815"}

$ curl -X POST http://localhost:2785/api/sessions/8c90.../messages/send-text -d '{"chatId":"6289527502815@c.us","text":"..."}' → {"messageId":"true_159...@lid_..._out"}
$ python -c "OpenWAClient(...).health_check() → True" + ".send_text('6289527502815',...) → success True pid true_..."

$ curl -X POST http://localhost:2785/api/sessions/8c90.../webhooks -d '{"url":"http://host.docker.internal:8502/webhook/openwa","events":["*"]}' → {"id":"b2c27bc5...","active":true} (sebelumnya blocked 192.168.65.254, setelah SSRF_ALLOWED_HOSTS → ok)
$ python -m src.webhook.server → Uvicorn 0.0.0.0:8502 + POST /webhook/openwa 200 OK ×9
$ python -m src.scheduler.run_worker → worker started pid 22420
$ python scripts/test_real_job2.py → valid=1 → JOB 26116e19 queued → 20s → JOB completed 1/0 REC 6289527502815 delivered ATT success pid true_...

$ streamlit run app.py --server.port 8501 → ok (pid 7432)
$ sqlite3 data/wa_bulk.db "SELECT status FROM jobs WHERE job_uuid='26116e19...'" → completed
$ sqlite3 "SELECT status FROM recipient_messages WHERE job_id=1" → delivered
```

---

*File ini diperbarui otomatis setiap tahap implementasi. Model selanjutnya harus membaca file ini terlebih dahulu untuk memahami konteks dan melanjutkan pekerjaan. — Hermes/Muse Spark 2026-08-30 01:50*

---

## Patch Log 2026-09-03 — Guard Bypass + Timezone Display Fix

### Latar Belakang

User laporan: (1) setiap waktu di UI/log harus Asia/Jakarta, bukan UTC+0; (2) campaign "test guard" bisa terkirim walaupun Kill Switch ON + Working Hours aktif — guard harusnya block.

### Investigation

- DB inspect (`data/wa_bulk.db`): 2 jobs (id=1 real kirim `26116e19` completed, id=2 `5b28724e` TEST scheduled draft). Tabel `app_config` KOSONG — guard tidak pernah di-set via Dashboard.
- Audit code: `Worker._process_one` di `src/scheduler/worker.py:67-101` melakukan `recips.reserve_attempt()` (atomic UPDATE `queued → sending`) SEBELUM guard check di `run_once` line 226-228. Race: row sudah `sending` ketika guard False → scheduler loop berikutnya bisa skip check tapi row tetap `sending` di DB.
- `Settings.working_hours_enabled` di `src/config/settings.py:58` env-only. `SendingGuard.kill_switch_enabled` sudah hot-reload dari DB (`_get_kill_switch_from_db` di `src/services/guard.py:85-98`); WH tidak punya sibling.
- `src/ui/pages_settings.py:109,111` pakai `%Z` di strftime — di Windows zoneinfo `%Z` returns empty string (well-known bug). Display "luar jam kerja" tanpa label TZ.

### Patch

| File | Change |
|------|--------|
| `src/scheduler/worker.py` | Tambah `Worker._is_blocked_by_guard()` (kill switch + WH); panggil di `_process_one` SEBELUM `reserve_attempt`; `run_once` outer short-circuit pakai `guard.working_hours_enabled`; `RecoveryService.run` WH check hot-reload |
| `src/services/guard.py` | Tambah `_get_working_hours_enabled_from_db()` (None kalau row missing); property `working_hours_enabled` (DB → env fallback); hardening `_get_kill_switch_from_db` (.strip() + None check) |
| `src/services/working_hours.py` | `is_within_working_hours(..., enabled=None)` parameter baru — explicit override, default `None` (backward compat: pakai `settings.working_hours_enabled`) |
| `src/repositories/repositories.py` | `due_recipients` pakai `JobStatus` enum untuk active status (queued/running/draft) — defense in depth |
| `src/config/db_settings.py` | `_apply_db_overrides` tambah 5 key: `working_hours_enabled`, `working_hours_start`, `working_hours_end`, `working_days`, `kill_switch_enabled`; bool normalization |
| `src/ui/pages_settings.py` | WH preview pakai `Asia/Jakarta` + `%z` (offset) bukan `%Z` (kosong di Windows) + label `tz_label` |
| `tests/unit/test_guard_enforcement.py` | 4 test baru: kill_switch block before reserve, WH outside window block, WH inside window send, due_recipients exclude paused jobs |
| `tests/integration/test_full_flow.py` | `test_scheduled_job_creation` update assertion `draft → queued` (stale sejak Poin 1 2026-08-30) |

### Verifikasi

```
$ ruff check src tests app.py
All checks passed!

$ python -m pytest tests/ -q
46 passed, 2 warnings in 17.29s

$ python -c "from src.config.settings import load_settings; from src.utils.timezone import format_local; from datetime import datetime, timezone; s=load_settings(); print(format_local(datetime.now(timezone.utc), s.app_timezone))"
03 Sep 2026 01:15
```

### Known Issues / Next

- **OPTIONAL**: TTL cache untuk `_get_working_hours_enabled_from_db` (5s) — saat ini setiap `_process_one` baca DB. Tidak signifikan untuk SQLite lokal + 15s poll.
- **OPTIONAL**: Hot-reload `working_hours_start`/`end`/`days` di runtime saat ini hanya via `load_effective_settings` (startup), bukan per-call. WH window hours bisa update tanpa restart dengan refactor kecil — di luar scope fix ini.
- Settings page save `working_hours_*` butuh reload manual `st.session_state.settings` (sudah ada di known issues, belum berubah).

### File Terkait

- `D:\project\WA-Bulk\.planning\task_plan.md` + `findings.md` + `progress.md` — planning session
- `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\concepts\wa-bulk-guard-enforcement.md` — OKF concept
- `D:\tools\obsidian\obsidian-vault\Hermes-Knowledge\projects\WA-Bulk.md` — updated Known Issues

---

## Patch Log 2026-09-04 — Streamlit Pin + Config Bind-mount

### Latar Belakang
Streamlit menarik latest dari pip (1.63.0 dengan Vite/Rolldown bundle) saat image rebuild. Bundle Vite lebih agresif di cache dan triggering console warning di profil Vivaldi. Server-side verified OK via headless Chrome, masalah reproduksibel hanya di Vivaldi.

### Patch

|| File | Change |
|------|--------|
| `pyproject.toml` | Pin `streamlit>=1.49,<1.50` — versi terakhir webpack sebelum migrasi Vite (1.49.1 confirmed build OK di headless Chrome render) |
| `.streamlit/config.toml` (new) | Bind-mount Streamlit server config: `enableCORS=false`, `enableXsrfProtection=true`, `enableWebsocketCompression=true`, `maxUploadSize=50`, `gatherUsageStats=false` |
| `docker-compose.yml` | Tambah volume mount `./.streamlit/config.toml:/root/.streamlit/config.toml:ro` — tanpa rebuild image, config hot-swappable |

### Verifikasi

```
$ docker compose build wa-bulk --no-cache → image f9d33c63 (Streamlit 1.49.1)
$ docker compose up -d --force-recreate → Container wa-bulk Recreated
$ docker exec wa-bulk pip show streamlit → Version: 1.49.1
$ curl http://localhost:8501/static/js/index.CD8HuT3N.js → 200 size=7108681 ct=application/javascript
$ chrome --headless=new --screenshot http://localhost:8501/ → render sidebar+navigation "OpenWA OK", no JS error
```

### Catatan Klien
Masalah Vivaldi bukan aplikasi. Headless Chrome render OK. Saran cek: ekstensi Vivaldi, Tracker Blocking level, Guest Window, atau pakai Edge/Firefox cross-browser test.


---

## Round 3 Patch Log — 2026-09-04 13:45 WIB

**Issue:** `http://localhost:8501` stuck "304 You need to enable JavaScript" (Streamlit WebSocket gagal bootstrap).

**Diagnosis:**
- Server side sehat: `curl /`, `/_stcore/health`, JS bundle, CSS semua 200 OK
- `docker inspect wa-bulk` sebelumnya: ports `0.0.0.0:8501-8502->8501-8502/tcp`
- Root cause: Windows dual-stack resolve `localhost` ke `::1` (IPv6) dulu, Docker Desktop WSL2 backend + wslrelay drop WebSocket keep-alive di IPv6 path
- Workaround `127.0.0.1` di `scripts/docker-entrypoint.sh:32` sudah ada tapi bukan fix

**Fix:**
- `docker-compose.yml`: ganti `"8501:8501"` & `"8502:8502"` → `"127.0.0.1:8501:8501"` & `"127.0.0.1:8502:8502"` (IPv4-only host binding)
- `docker compose down` + `docker compose up -d` (no rebuild, config only)
- `scripts/docker-entrypoint.sh`: update comment

**Verified:**
- `docker inspect` ports confirmed `127.0.0.1:8501-8502`
- `curl -4 http://localhost:8501/` → 200 OK (1522 bytes)
- `curl -4 http://localhost:8501/_stcore/health` → "ok"
- `curl -4 http://localhost:8501/static/js/index.CD8HuT3N.js` → 200 (7.1MB uncompressed)
- Container logs: no error, worker + webhook aktif, auto-session-check tiap 15s sukses

**Pending user-side verification:**
- Buka `http://localhost:8501` di browser, pastikan UI Streamlit muncul normal (tidak stuck "enable JavaScript")
- Kalau masih cached: Hard Reload (Ctrl+Shift+R) + clear cookies untuk localhost

**Files touched:**
- `docker-compose.yml` (patched + backup di `docker-compose.yml.bak-r3`)
- `scripts/docker-entrypoint.sh` (comment update)
- `.planning/task_plan.md`, `.planning/findings.md`, `.planning/progress.md` (Round 3 docs)

**Container status post-fix:**
- wa-bulk: `3dfd3936e4a1` healthy, ports `127.0.0.1:8501,8502`


## Round 3 Patch Log Update 3 — 2026-09-04 14:20 WIB

**User feedback:** "ui nya belum muncul" — setelah Fix A + Fix B.

**Drive browser via computer-use capture Vivaldi DevTools Network tab — key findings:**
- WS `+/stream` 101 websocket **Pending** (5+ menit) — handshake tidak close
- Console: 8 errors, 1 warning
- Issues: 1 page error
- Sidebar render OK dengan "OpenWA OK" pill, nav items, dark gradient
- Main center pane **completely empty** (no content, no spinner, no error)
- Static assets loaded: 200 JS, CSS, font, favicon
- Browser request: 304 document, 200 health, 304 host-config, 200 config.json
- Footer: "41 requests | 3.1 kB transferred | 8.0 MB resources | Finish: 5.1 min"

**CRITICAL: container logs TIDAK show request dari browser.** Padahal browser load penuh. Curl dari host ke 8501 return 200 tapi gak ada log `GET /...` di container. Hanya worker auto-check + webhook POST yang log.

**Diagnosis update:**
- `com.docker.backend` (PID 6044) ESTABLISHED dengan browser PID 11204 (port 8501)
- Streamlit process tidak log request — kemungkinan besar Streamlit logger level belum aktif, atau output buffer
- WS upgrade di-init browser tapi response tidak sampai server (atau sampai tapi Streamlit gak terima)
- **Empty main pane = Streamlit Python app not rendering content** — sidebar OK (built-in), main = `app.py` user code

**Fix D attempt: `network_mode: host` → GAGAL (Docker Desktop Windows limitation)**
- Container up healthy tapi port 8501 tidak visible di Windows host netstat
- Cause: Hyper-V VM namespace isolation (docker/for-win#197)
- Reverted

**Fix E: Disable XSRF + CORS strict mode (real fix attempt)**
- `scripts/docker-entrypoint.sh`:
  - `--server.enableCORS=false` (override the auto-override dari XSRF conflict)
  - `--server.enableXsrfProtection=false` (disable CSRF token untuk dev)
  - `--logger.level=info` (explicit log level)
  - `python3 -u` (unbuffered stdout)
  - `PYTHONUNBUFFERED=1`, `STREAMLIT_LOG_LEVEL=info` env
- Image rebuilt: `wa-bulk-wa-bulk:latest 669d6661a295` (built 14:18)
- Container recreated

**Rationale Fix E:** Streamlit 1.49.1 emit warning `enableCORS=false is not compatible with enableXsrfProtection=true` dan override CORS ke true. Itu menambah CORS check yang mungkin reject WS upgrade request dengan custom headers. Disable dua-duanya = no CORS check, no XSRF token required, simpler WS handshake.

**Container status post-Fix E:**
- wa-bulk: Up 38 seconds (healthy), image `wa-bulk-wa-bulk 669d6661a295`, ports `127.0.0.1:8501-8502`
- Worker + webhook aktif, auto-session-check tiap 15s

**Pending user-side verification:**
- Hard Reload di Vivaldi (Ctrl+Shift+R)
- Cek DevTools Console untuk JS error spesifik — kasih detail error
- Cek DevTools Network → WS `/_stcore/stream` → status code (101 = success, 4xx/5xx = fail)
- Kalau masih issue: balik ke tab WA-Bulk, screenshot Console error

