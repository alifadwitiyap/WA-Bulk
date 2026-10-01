# WA-Bulk

Aplikasi **WhatsApp bulk sender** untuk penggunaan personal/ad-hoc: kirim pesan massal terjadwal atau langsung, dengan dashboard monitoring, antrian kerja, dan **responsible sending guard** (rate limiting, jitter, cooldown) agar pengiriman tetap terkontrol dan tidak mendadak banjir.

Dibangun di atas [Streamlit](https://streamlit.io/) (dashboard) + [OpenWA](https://github.com/rmyndharis/OpenWA) (WhatsApp provider, container terpisah), database SQLite.

> **Built 4 Life <span style="color:#DC2626;">♥</span> — From real life needs to real life solutions.**

---

## 📌 Konteks

WA-Bulk lahir dari kebutuhan nyata: kirim WhatsApp ke banyak penerima (ucapan, pengumuman, follow-up) **tanpa** sewa SaaS broadcast mahal atau pakai tool spam sembarangan. Filosofi:

- **Responsible sending, bukan bypass.** Guard di WA-Bulk adalah kontrol operasional (rate limit per menit/jam/hari, delay random, batch size, cooldown setelah gagal beruntun, kill switch) — **bukan** cara memperdaya proteksi WhatsApp/Meta. Lihat `src/services/guard.py`.
- **Idempotent & recovery.** Setiap send attempt punya key idempotency; worker crash/restart tidak menduplikasi pengiriman. Webhook OpenWA memperbarui status `delivered`/`read` ke DB.
- **Working hours.** Bisa batasi pengiriman hanya di jam kerja tertentu (default mati).
- **Audit trail.** Semua percobaan + event webhook tersimpan; divisualisasi di Logs/Audit.

Kasus pakai: broadcast ucapan selamat/anniversary ke ratusan kontak, pengingat terjadwal, pengumuman komunitas.

---

## ✨ Fitur

| Fitur | Menu | Deskripsi |
|---|---|---|
| **Upload & Create Job** | Upload | Import Excel/CSV (`nama`, `phone`, `message`, opsional `send_at` per baris), validasi nomor + parsing tanggal Excel serial, preview sebelum commit |
| **Jobs** | Jobs | Semua job: status (draft/queued/running/paused/completed/blocked), progress per recipient, pause/resume/cancel |
| **Job Detail** | Job Detail | Rincian per-penerima: status antrian, retry count, error terakhir, timeline webhook |
| **Scheduler / Queue** | Scheduler | Kesehatan antrian, status guard, pemakaian rate limit, worker heartbeat — live |
| **Settings** | Settings | Ubah rate limit, delay, working hours, cooldown tanpa restart |
| **Logs / Audit** | Logs/Audit | Log terstruktur + riwayat event webhook |
| **Setup** | Setup | Konfigurasi kredensial OpenWA via form (disimpan DB, override `.env`) |

**State machine job:** `draft → queued → running → (paused) → completed | completed_with_errors | blocked | cancelled`

**Status penerima:** `pending → scheduled → queued → sending → sent → delivered → read` (atau `failed` / `invalid` / `unknown` saat timeout).

---

## 🏗️ Arsitektur

```mermaid
graph TB
    UI[Streamlit Dashboard :8501]
    WH[Webhook Server :8502]
    SCH[Scheduler :poll]
    WORKER[Worker :send]
    GUARD[Responsible Sending Guard]
    WHRS[Working Hours]
    DB[(SQLite WAL<br/>wa_bulk.db)]
    OWA[OpenWA Container :2785]
    RECOV[Recovery :startup]

    UI --> DB
    SCH --> WORKER
    WORKER --> GUARD
    GUARD --> WHRS
    WORKER --> OWA
    WORKER --> DB
    WH --> DB
    WH --> OWA
    RECOV --> OWA
    RECOV --> DB
```

Tiga proses berjalan terpisah dalam satu container:

1. **`streamlit run app.py`** — dashboard UI (:8501)
2. **`python -m src.scheduler.run_worker`** — scheduler poll + worker kirim (rate-limited guard)
3. **`python -m src.webhook.server`** — webhook receiver (:8502), catat status delivery OpenWA

Lapisan kode:

```
app.py                     # entry point Streamlit multi-page
src/ui/                    # halaman dashboard + helper UI
src/services/              # guard, job_service, parser, validator, phone, send_at, working_hours
src/scheduler/             # worker + run_worker (poll queue, kirim via OpenWA)
src/webhook/               # server + receiver (FastAPI/uvicorn)
src/repositories/          # SQLAlchemy repos + database.py (engine, WAL pragmas)
src/integrations/openwa_client.py  # HTTP client ke OpenWA
src/domain/                # models + enums (state machine)
src/config/                # settings (pydantic-settings) + db_settings
src/utils/                 # timezone (UTC→Asia/Jakarta), logging, idempotency
```

Database: SQLite WAL, 6 tabel (job, recipient, send_attempt, app_config, audit). Lihat `docs/architecture.md` untuk skema lengkap.

---

## 🚀 Instalasi & Penggunaan

### Prasyarat

- [Docker](https://www.docker.com/) + Docker Compose (termudah), **atau** Python 3.10+ tanpa Docker
- Container **OpenWA** jalan di `http://localhost:2785` (scan QR sekali untuk login WA)

### Opsi 1 — Installer sekali jalan (recommended, VPS Windows)

```powershell
git clone --recurse-submodules https://github.com/alifadwitiyap/WA-Bulk.git
cd WA-Bulk
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

Installer akan (semua otomatis):

1. Cek prasyarat (Docker + git)
2. Ambil **OpenWA** (submodule) — clone `--recurse-submodules` atau otomatis oleh installer
3. Buat `.env` dari template
4. Set engine OpenWA ke **Baileys** + batas RAM `1200m` (hemat ~750 MB vs Chromium)
5. Build image, jalankan **OpenWA** (`:2785`) lalu **WA-Bulk** (`:8501` + webhook `:8502`)
6. Tunggu keduanya sehat + verifikasi

Opsi installer:

```powershell
.\scripts\install.ps1 -OpenwaMemLimit 1500m   # batas RAM lain
.\scripts\install.ps1 -SkipOpenwa             # OpenWA di mesin lain
.\scripts\install.ps1 -NoBuild                # pakai image yang sudah ada
```

**Setelah installer selesai, 2 langkah manual (sekali saja):**

1. **Scan QR:** http://localhost:2785 → Sessions → scan (HP: WhatsApp → Linked Devices → Link a Device)
2. **Isi kredensial:** http://localhost:8501 → menu **Setup** → isi Token + Session ID

> ⚠️ Sudah pakai OpenWA sebelumnya (Chromium)? Ganti ke Baileys berarti **auth dir baru** → wajib scan QR ulang sekali.

**Perintah harian:**

```powershell
.\scripts\up.ps1      # start semua
.\scripts\down.ps1    # stop (data tetap)
docker logs wa-bulk -f
```

### Opsi 1b — Docker sekali klik (sudah punya OpenWA)

```powershell
cd WA-Bulk
.\scripts\setup.ps1   # build & start WA-Bulk, auto-start OpenWA jika ada
```

**Stop:**

```powershell
.\scripts\down.ps1
# atau
docker compose down                    # data tetap (volume)
# JANGAN: docker compose down -v  (hapus volume = data hilang!)
```

### Opsi 2 — Docker manual

```powershell
# OpenWA terpisah
cd WA-Bulk/OpenWA; docker compose up -d   # buka http://localhost:2785, scan QR

# WA-Bulk
cd WA-Bulk
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose build
docker compose up -d
curl http://localhost:8501          # dashboard
curl http://localhost:8502/health   # webhook server
docker logs wa-bulk -f
```

> Catatan teknis: di dalam Docker, WA-Bulk menjangkau OpenWA host via `host.docker.internal:2785` (sudah di-override di `docker-compose.yml`). Binding port hanya `127.0.0.1` (IPv4-only) + WebSocket compression dimatikan di `.streamlit/config.toml` — keduanya menghindari WS frame drop di WSL2 relay Docker Desktop Windows.

### Opsi 2b — Single compose pull keduanya (Docker Hub)

Jika WA-Bulk sudah dipush ke Docker Hub, di mesin lain cukup:

```bash
cp .env.example .env   # isi via Dashboard juga bisa
docker compose -f docker-compose.hub.yml pull   # pull OpenWA + WA-Bulk
docker compose -f docker-compose.hub.yml up -d  # keduanya nyala, WA-Bulk tunggu OpenWA healthy
docker compose -f docker-compose.hub.yml logs -f
```

`docker-compose.hub.yml` = 2 service: `openwa` (:2785) + `wa-bulk` (:8501/:8502), `depends_on: openwa healthy`, volume `openwa_openwa-data`.

**Push ke Docker Hub (sebagai owner):**

```bash
docker compose build
docker tag wa-bulk:latest YOUR_DOCKERHUB_USERNAME/wa-bulk:latest
docker login
docker push YOUR_DOCKERHUB_USERNAME/wa-bulk:latest
# lalu edit docker-compose.hub.yml: image: YOUR_USERNAME/wa-bulk:latest
```

### Opsi 3 — Tanpa Docker (3 terminal)

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/macOS
pip install -e ".[dev]"
cp .env.example .env           # isi OPENWA_* token dulu

streamlit run app.py                # terminal 1 → :8501
python -m src.scheduler.run_worker  # terminal 2 (worker)
python -m src.webhook.server        # terminal 3 → :8502
```

### Setup kredensial (via Dashboard, tanpa edit `.env`)

Buka http://localhost:8501 → **Setup** (ikon 🧭):

1. **Lihat status** atas: OpenWA URL, Token (masked), Session, + badge Healthy ✅ / Not ready ⚠️
2. **Form Kredensial:**
   - **Base URL:** `http://host.docker.internal:2785` (Docker) / `http://localhost:2785` (manual)
   - **API Token:** dari OpenWA → Settings → API Key, atau file `OpenWA/data/.api-key` (format `owa_k1_...`)
   - **Session ID:** `GET http://localhost:2785/api/sessions` pakai Bearer token, atau lihat URL dashboard OpenWA
   - **Webhook Secret:** kosongkan kalau masih `change_me` (skip HMAC)
   - Klik **Simpan Kredensial** → tersimpan ke DB `AppConfig` (override `.env`), langsung dipakai worker
3. **Test Health** → harus ✅. Jika ❌: `curl -X POST -H "Authorization: Bearer ***" http://localhost:2785/api/sessions/<ID>/start` lalu `docker restart wa-bulk`
4. **Tutorial** di kanan: 5 langkah cari token/session + link OpenWA Dashboard

> Alternatif manual: edit `.env` → `docker restart wa-bulk`

### Setup Webhook (development)

Docker compose sudah map port 8502 ke host. Script helper bisa cek apakah konfigurasi webhook sudah benar:

```bash
cd WA-Bulk
./scripts/webhook-setup.sh
```

Script akan print apakah `WEBHOOK_PUBLIC_URL` di `.env` cocok dengan akses dari container OpenWA.

### Alur pakai sehari-hari

1. Siapkan Excel/CSV kolom: `nama`, `phone`, `message`, (opsional) `send_at`
2. **Upload & Create Job** → pilih file → validasi otomatis (format nomor, tanggal) → preview → **Create**
3. Job masuk antrian → worker kirim sesuai rate limit + delay random
4. Pantau di **Jobs** / **Job Detail** / **Scheduler**
5. **pause** / **resume** / **cancel** kapan saja; webhook update status `delivered`/`read` otomatis

---

## ⚙️ Konfigurasi (`.env`)

```ini
# OpenWA
OPENWA_BASE_URL=http://localhost:2785
OPENWA_API_TOKEN=owa_k1_xxx
OPENWA_SESSION_ID=your_session_id
OPENWA_TIMEOUT_SECONDS=30

# Webhook
WEBHOOK_SECRET=change_me_or_set_a_strong_secret
WEBHOOK_PUBLIC_URL=http://host.docker.internal:8502/webhook/openwa
WEBHOOK_PORT=8502

# Responsible sending guard (default konservatif)
SCHEDULER_POLL_SECONDS=15
MAX_MESSAGES_PER_MINUTE=10
MAX_MESSAGES_PER_HOUR=100
MAX_MESSAGES_PER_DAY=500
MIN_DELAY_SECONDS=5
MAX_DELAY_SECONDS=15          # random jitter antar pesan
BATCH_SIZE=10
COOLDOWN_AFTER_CONSECUTIVE_FAILURES=5
COOLDOWN_SECONDS=900
MAX_RETRIES=3
RETRY_BACKOFF_SECONDS=60

# Working hours (default mati)
WORKING_HOURS_ENABLED=false
WORKING_HOURS_START=00:00
WORKING_HOURS_END=23:59
WORKING_DAYS=mon,tue,wed,thu,fri,sat,sun

# Lainnya
APP_TIMEZONE=Asia/Jakarta
DATABASE_URL=sqlite:///data/wa_bulk.db
LOG_LEVEL=INFO
```

Semua nilai guard bisa diubah live dari **Settings** (disimpan DB, override `.env`).

---

## 🧪 Testing

```bash
pip install -e ".[dev]"     # pytest, pytest-cov, ruff
pytest                      # unit + integration
ruff check .                # lint
ruff format .               # format
```

Cakupan: guard enforcement, idempotency, parser/validator, phone normalization, `send_at` parsing (termasuk Excel serial), working hours, DB refresh, navigasi UI, entrypoint LF-only, UTF-8 truncation. Mock OpenWA: `tests/fixtures/mock_openwa.py`.

---

## 📁 Dokumentasi

| File | Isi |
|---|---|
| `docs/architecture.md` | Diagram komponen, data flow, skema DB (6 tabel) |
| `docs/openwa_integration.md` | Mapping endpoint OpenWA yang dipakai |
| `docs/runbook.md` | Operasional harian: backup, recovery, troubleshooting |
| `docs/runbook.md` | Operasional harian: backup, recovery, troubleshooting Docker |
| `DESIGN.md` / `design-system/wa-bulk/MASTER.md` | Design tokens, aturan UI |
| `UI_AUDIT.md` | Audit aksesibilitas (WCAG AA) |

---

## 🧭 Troubleshooting cepat

| Gejala | Fix |
|---|---|
| Dashboard badge "OpenWA down" | Cek container OpenWA jalan; `curl http://localhost:2785` |
| Job stuck `queued` | Buka **Scheduler**: worker jalan? Guard cooldown aktif? `docker logs wa-bulk` |
| Session disconnect | `POST http://localhost:2785/api/sessions/<ID>/start` (Bearer token) → `docker restart wa-bulk` |
| Port bentrok (8501/8502/2785) | Lihat `docs/runbook.md` |
| Webhook status tidak update | Cek `WEBHOOK_PUBLIC_URL` reachable dari container OpenWA; `GET :8502/health` |
| Nomor ditandai invalid | Format nomor divalidasi saat upload; cek kode negara |

---

## 🔒 Catatan kepatuhan

WA-Bulk alat **personal/ad-hoc**, bukan alat spam massal komersial. Gunakan untuk audiens yang sudah sepakat menerima pesan Anda. Rate limit default sengaja rendah (10/menit, 100/jam) — naikkan hanya jika Anda paham risiko akun. Pengirim bertanggung jawab atas isi dan frekuensi pesan.

---

## 📄 Lisensi

Pribadi — semua hak dilindungi.

Built 4 Life ♥ — From real life needs to real life solutions.
