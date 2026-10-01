# AGENT-SETUP.md — Panduan Instalasi WA-Bulk untuk AI Agent

> **Untuk siapa:** AI agent (Claude Code, Codex, Cursor, Hermes, dll) yang diminta
> meng-install WA-Bulk di komputer user.
> **Tujuan:** membuat **WA-Bulk** + **OpenWA** benar-benar NYALA dan terverifikasi,
> tanpa menebak-nebak dan tanpa merusak data yang sudah ada.

Baca seluruh file ini sebelum menjalankan perintah apa pun.

---

## 0. Ringkasan arsitektur (WAJIB dipahami dulu)

```
┌─────────────────────────────────────────────────────────┐
│  VPS / PC Windows                                       │
│                                                         │
│  ┌──────────────────┐        ┌──────────────────────┐   │
│  │  wa-bulk         │        │  openwa-api          │   │
│  │  (1 container)   │        │  (1 container)       │   │
│  │                  │        │                      │   │
│  │  :8501 Streamlit │──HTTP─▶│  :2785 REST API      │   │
│  │  :8502 webhook   │        │  engine: Baileys     │   │
│  └──────────────────┘        └──────────────────────┘   │
│         │  SQLite                     │                 │
│         ▼                             ▼                 │
│    volume wa_data              volume openwa_openwa-data │
└─────────────────────────────────────────────────────────┘
```

**Fakta penting yang sering bikin agent salah:**

| Fakta | Konsekuensi |
|---|---|
| WA-Bulk butuh OpenWA untuk kirim pesan | Start **OpenWA dulu**, baru WA-Bulk |
| `OpenWA/` adalah **git submodule** | `git clone` biasa → folder kosong → `submodule update` wajib |
| Config OpenWA asli di **named volume** `openwa_openwa-data`, **bukan** `OpenWA/data/` | Jangan edit `OpenWA/data/*` — itu salinan lama, bukan yang dipakai |
| Engine default = `whatsapp-web.js` (Chromium, ~950 MB) | Set `ENGINE_TYPE=baileys` (hemat ~750 MB) |
| Port WA-Bulk dari compose: **8501** & **8502** | Kalau user bilang `8511`, itu mapping lama/docker lain — cek `docker ps` |
| Ganti engine = auth dir baru | **Wajib scan QR ulang** sekali |

---

## 1. Preflight — cek dulu, jangan langsung install

Jalankan ini dan **laporkan hasilnya ke user** sebelum lanjut:

```powershell
# Windows
docker --version          # butuh Docker Desktop yang RUNNING, bukan cuma terinstall
docker ps                 # kalau error -> Docker Desktop belum jalan, MINTA user buka dulu
docker compose version    # butuh v2 (perintah: docker compose, bukan docker-compose)
git --version             # butuh git (untuk submodule OpenWA)
```

**Kalau `docker ps` gagal → STOP.** Jangan coba install. Beri tahu user:
> "Docker Desktop belum jalan. Buka Docker Desktop, tunggu sampai status 'Running', lalu bilang saya untuk lanjut."

### Cek kondisi yang sudah ada (jangan asal timpa!)

```powershell
docker ps -a --format "{{.Names}}\t{{.Status}}"
docker volume ls | Select-String "openwa|wa_data"
```

| Ditemukan | Artinya | Tindakan |
|---|---|---|
| `wa-bulk` Up | Sudah terinstall | Jangan reinstall — cek health saja |
| `openwa-api` Up | OpenWA jalan | Lanjut ke WA-Bulk |
| volume `openwa_openwa-data` ada | **Sudah pernah scan QR** | ⚠️ **JANGAN hapus volume** — WA user akan hilang |

---

## 2. Instalasi — jalur utama (otomatis)

```powershell
git clone --recurse-submodules https://github.com/alifadwitiyap/WA-Bulk.git
cd WA-Bulk
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

`install.ps1` melakukan semuanya: cek prasyarat → ambil submodule OpenWA →
buat `.env` → set engine Baileys → build → start OpenWA → start WA-Bulk → verifikasi.

**Kalau lupa `--recurse-submodules`:** installer otomatis menjalankan
`git submodule update --init --recursive OpenWA`. Tidak perlu clone ulang.

**Opsi:**
```powershell
.\scripts\install.ps1 -OpenwaMemLimit 1500m   # batas RAM lain (default 1200m)
.\scripts\install.ps1 -SkipOpenwa             # OpenWA di mesin lain
.\scripts\install.ps1 -NoBuild                # pakai image yang sudah ada
```

### Kalau installer gagal — jalur manual (fallback)

```powershell
# 1. OpenWA
git submodule update --init --recursive OpenWA
cd OpenWA
# set engine (WAJIB, kalau tidak Chromium makan ~950 MB)
Add-Content .env "ENGINE_TYPE=baileys"
Add-Content .env "OPENWA_MEM_LIMIT=1200m"
docker compose up -d openwa-api
cd ..

# 2. WA-Bulk
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose build
docker compose up -d
```

---

## 3. VERIFIKASI — ini bagian yang tidak boleh dilewati

Agent **wajib** membuktikan keduanya nyala. Jangan katakan "selesai" tanpa output ini.

### 3.1 Container nyala?

```powershell
docker ps --format "{{.Names}}\t{{.Status}}"
```
**Harus muncul:** `wa-bulk` (Up) **dan** `openwa-api` (Up/healthy).

### 3.2 Health check (yang paling penting)

```powershell
# OpenWA
curl.exe -s http://localhost:2785/api/health
# Harus: {"status":"ok",...}

# Webhook WA-Bulk
curl.exe -s http://localhost:8502/health
# Harus: {"status":"ok","service":"wa-bulk-webhook"}

# Dashboard WA-Bulk (harus HTTP 200)
curl.exe -s -o NUL -w "%{http_code}" http://localhost:8501
```

### 3.3 Engine benar-benar Baileys?

```powershell
docker exec openwa-api printenv ENGINE_TYPE
# Harus: baileys

docker logs openwa-api --tail 50 | Select-String "Engine plugin enabled"
# Harus: "Engine plugin enabled: baileys"
```

### 3.4 Batas RAM terpasang?

```powershell
docker inspect openwa-api --format "{{.HostConfig.Memory}}"
# 1258291200 = 1200 MB (bukan 2147483648/2GB)
docker stats --no-stream --format "{{.Name}}\t{{.MemUsage}}" openwa-api
# Harusnya ~120-260 MB, BUKAN ~950 MB
```

### 3.5 Sesi WhatsApp siap?

```powershell
$tok = (Get-Content OpenWA\data\.api-key -Raw).Trim()
$sid = (Select-String -Path .env -Pattern "^OPENWA_SESSION_ID=(.+)" ).Matches.Groups[1].Value
curl.exe -s -H "Authorization: Bearer $tok" "http://localhost:2785/api/sessions/$sid"
```
- `"status":"ready"` → ✅ siap kirim
- `"status":"qr_ready"` → butuh user scan QR (lihat §4)

---

## 4. Langkah manual yang TIDAK bisa dilakukan agent

Beri tahu user dengan jelas — **agent tidak bisa scan QR atau memegang HP**.

### 4.1 Scan QR WhatsApp

> Buka **http://localhost:2785** → **Sessions** → klik session → scan QR.
> Di HP: **WhatsApp → Settings → Linked Devices → Link a Device**.

Tunggu user bilang sudah. Lalu verifikasi ulang §3.5 sampai `"status":"ready"`.

### 4.2 Isi kredensial di Dashboard

> Buka **http://localhost:8501** → menu **Setup** → isi **API Token** + **Session ID** → Simpan.

Token ada di OpenWA (Settings → API Key) atau file `.api-key`.

---

## 5. Jebakan yang sudah pernah terjadi (jangan diulang)

| Gejala | Penyebab | Solusi |
|---|---|---|
| `OpenWA/` kosong setelah clone | gitlink tanpa `.gitmodules` (bug lama, sudah diperbaiki) | `git submodule update --init --recursive OpenWA` |
| `no submodule mapping found` | `.gitmodules` hilang | Pastikan `.gitmodules` ada; `git submodule sync` |
| OpenWA makan ~950 MB | Masih engine Chromium | Set `ENGINE_TYPE=baileys` + recreate container |
| Config OpenWA tidak berubah | Edit `OpenWA/data/.env.generated` (bukan yang dipakai) | Edit `OpenWA/.env` (dibaca compose), lalu `docker compose up -d --force-recreate openwa-api` |
| Port 8501 kosong | Container `wa-bulk` belum dibuat | `docker compose up -d` |
| Status delivered/read tidak update | Webhook tak jalan / `WEBHOOK_PUBLIC_URL` salah | Cek `:8502/health`, cek webhook terdaftar di OpenWA |
| Session `disconnected` setelah restart | Perlu start ulang | `curl -X POST -H "Authorization: Bearer <tok>" http://localhost:2785/api/sessions/<sid>/start` |
| Job stuck `queued` | Worker tidak jalan / kill switch ON | Cek `docker logs wa-bulk`; cek Settings → Guard |

---

## 6. Perintah harian (berikan ke user)

```powershell
.\scripts\up.ps1              # start semua
.\scripts\down.ps1            # stop (data TETAP)
docker logs wa-bulk -f        # lihat log
docker stats --no-stream      # cek RAM
```

> ⚠️ **JANGAN PERNAH** `docker compose down -v` — itu menghapus volume = **data job & sesi WhatsApp hilang permanen**.

---

## 7. Checklist akhir agent

Sebelum bilang "selesai", pastikan semua ✅:

- [ ] `docker ps` menunjukkan `wa-bulk` Up **dan** `openwa-api` Up
- [ ] `:2785/api/health` → `status: ok`
- [ ] `:8502/health` → `status: ok`
- [ ] `:8501` → HTTP 200
- [ ] `docker exec openwa-api printenv ENGINE_TYPE` → `baileys`
- [ ] RAM OpenWA < 300 MB (bukan ~950 MB)
- [ ] Sesi WA → `status: ready` (atau sudah diberitahu user untuk scan QR)
- [ ] User sudah diberi tahu 2 langkah manual (§4)
- [ ] Tidak ada volume/data yang terhapus

**Laporkan ke user dalam format:**
```
WA-Bulk  : http://localhost:8501  (HTTP 200) ✅
OpenWA   : http://localhost:2785  (health ok) ✅
Engine   : baileys (RAM 152 MB) ✅
Sesi WA  : ready ✅
Langkah manual: (kalau ada)
```

---

## 8. Batasan agent (jujur ke user)

Agent **tidak bisa**:
- Scan QR WhatsApp (butuh HP fisik)
- Memverifikasi pesan benar-benar sampai (butuh lihat HP user)
- Mengetahui isi `data/wa_bulk.db` pengguna tanpa izin

Agent **bisa**:
- Install, start, verifikasi health, cek engine & RAM
- Diagnosa error dari log
- Menyiapkan semua yang dibutuhkan sebelum langkah manual user
