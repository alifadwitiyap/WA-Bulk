# WA-Bulk

Aplikasi personal untuk mengirim WhatsApp bulk secara ad hoc dan terjadwal, dengan dashboard monitoring dan mekanisme pengiriman yang bertanggung jawab.

---

## 🚀 Setup Paling Gampang (Docker — 1 perintah, auto pull OpenWA + WA-Bulk)

### Opsi 1: Sekali klik (WA-Bulk + OpenWA otomatis)

```powershell
cd D:\project\WA-Bulk
.\scripts\up.ps1
# atau
.\scripts\setup.ps1   # juga auto-start OpenWA jika ada
```

`up.ps1` akan: start **OpenWA** (`openwa-api` di `http://localhost:2785`) → build & start **WA-Bulk** (`http://localhost:8501` + webhook `8502`) → cek health.

Buka:
- **WA-Bulk:** http://localhost:8501 → menu **Setup** (paling atas)
- **OpenWA:** http://localhost:2785 (scan QR pertama kali)

### Opsi 2: Single compose yang pull keduanya (untuk Docker Hub)

Jika sudah push WA-Bulk ke Docker Hub, user lain tinggal:

```bash
# di mesin baru, setelah git clone atau download docker-compose.hub.yml + .env.example
cp .env.example .env   # isi nanti via Dashboard juga bisa
docker compose -f docker-compose.hub.yml pull   # pull OpenWA + WA-Bulk
docker compose -f docker-compose.hub.yml up -d  # keduanya nyala, WA-Bulk tunggu OpenWA healthy
docker compose -f docker-compose.hub.yml logs -f
```

File `docker-compose.hub.yml` mendefinisikan **2 service**: `openwa` (port 2785) + `wa-bulk` (8501/8502) dengan `depends_on: openwa healthy` + volume `openwa_openwa-data` (data WA tetap).

**Push ke Docker Hub (untuk Anda sebagai owner):**

```bash
# 1) Build & tag
docker compose build
docker tag wa-bulk:latest YOUR_DOCKERHUB_USERNAME/wa-bulk:latest
docker tag openwa-openwa-api:latest YOUR_DOCKERHUB_USERNAME/openwa:latest  # opsional, jika mau publish OpenWA juga

# 2) Push
docker login
docker push YOUR_DOCKERHUB_USERNAME/wa-bulk:latest

# 3) Edit docker-compose.hub.yml: ganti `image: wa-bulk:latest` jadi `image: YOUR_USERNAME/wa-bulk:latest`
#    lalu user lain cukup `docker compose -f docker-compose.hub.yml pull && up -d` tanpa build.
```

---

## 🧭 Setup Kredensial via Dashboard (tanpa edit .env)

Buka **http://localhost:8501 → Setup** (menu paling atas, ikon 🧭):

1. **Lihat status** atas: OpenWA URL, Token (masked), Session, + badge Healthy ✅ / Not ready ⚠️
2. **Form Kredensial:**
   - **Base URL:** `http://host.docker.internal:2785` (Docker) atau `http://localhost:2785` (manual)
   - **API Token:** dari OpenWA → `http://localhost:2785` → Settings → API Key, atau file `WA-Bulk/OpenWA/data/.api-key` (diawali `owa_k1_...`)
   - **Session ID:** `GET http://localhost:2785/api/sessions` pakai Bearer token, atau lihat URL dashboard (contoh `***REDACTED-...`)
   - **Webhook Secret:** kosongkan jika `change_me` (skip HMAC)
   - Klik **Simpan Kredensial** → tersimpan ke DB `AppConfig` (override `.env`), langsung dipakai worker
3. **Test Health** → harus ✅, jika ❌ ikuti hint: `curl -X POST -H "Authorization: Bearer <TOKEN>" http://localhost:2785/api/sessions/<ID>/start` lalu `docker restart wa-bulk`
4. **Tutorial** di kanan: 5 langkah lengkap cara cari token/session + link OpenWA Dashboard

> Alternatif manual tetap bisa: edit `D:\project\WA-Bulk\.env` → `docker restart wa-bulk`

---

## 📋 Opsi Manual tanpa up.ps1

```powershell
# OpenWA terpisah
cd WA-Bulk/OpenWA; docker compose up -d; # buka http://localhost:2785 scan QR

# WA-Bulk saja
cd D:\project\WA-Bulk
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose build; docker compose up -d
curl http://localhost:8501; curl http://localhost:8502/health; docker logs wa-bulk -f
```

**Stop:**
```powershell
.\scripts\down.ps1
# atau
docker compose down                    # WA-Bulk saja, volume tetap
docker compose -f docker-compose.hub.yml down  # keduanya
# JANGAN down -v (hapus volume = data hilang!)
```

**Troubleshooting:** lihat `BREAKDOWN.md` Section 8 (tabel gejala → fix: disconnected, SSRF block, port bentrok).

---

## 🛠️ Mode Manual tanpa Docker (3 terminal)

```bash
python -m venv venv; venv\Scripts\activate
pip install -e .; cp .env.example .env  # isi token
streamlit run app.py                  # 8501
python -m src.scheduler.run_worker    # worker
python -m src.webhook.server          # 8502
```

---

## 📁 Struktur & Docs

- `BREAKDOWN.md` — 13 epic, Section 8 panduan Docker minim error
- `docs/openwa_integration.md` — mapping endpoint real v0.23.3
- `docs/runbook.md` — operasional
- `src/utils/timezone.py` — konversi UTC → Asia/Jakarta untuk UI

## Lisensi

Pribadi.
