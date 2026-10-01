# WA-Bulk — Installer VPS Windows
#
# Sekali jalan: cek prasyarat -> siapkan .env -> clone OpenWA (submodule) ->
# set engine Baileys -> build -> up -> tunggu sehat.
#
# Pakai:
#   powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
#
# Opsi:
#   -OpenwaMemLimit 1200m    Batas RAM container OpenWA (default 1200m)
#   -SkipOpenwa              Jangan jalankan OpenWA (pakai OpenWA di mesin lain)
#   -NoBuild                 Lewati build (pakai image yang sudah ada)
#
param(
    [string]$OpenwaMemLimit = "1200m",
    [switch]$SkipOpenwa,
    [switch]$NoBuild
)

$ErrorActionPreference = "Continue"
$PSNativeCommandUseErrorActionPreference = $false

function Step($n, $m) { Write-Host "`n[$n] $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "  OK   $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  WARN $m" -ForegroundColor Yellow }
function Fail($m) { Write-Host "  FAIL $m" -ForegroundColor Red; exit 1 }

$root = if ($PSScriptRoot) { (Resolve-Path "$PSScriptRoot/..").Path } else { (Get-Location).Path }
Set-Location $root

Write-Host "=============================================="
Write-Host " WA-Bulk Installer (VPS Windows)"
Write-Host "=============================================="

# ── 1. Prasyarat ────────────────────────────────────────────────────
Step 1 "Cek prasyarat"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Fail "Docker tidak ditemukan di PATH. Install Docker Desktop dulu."
}
docker ps *> $null
if ($LASTEXITCODE -ne 0) { Fail "Docker daemon tidak jalan. Buka Docker Desktop lalu ulangi." }
Ok "Docker jalan"

docker compose version *> $null
if ($LASTEXITCODE -ne 0) { Fail "docker compose (v2) tidak tersedia." }
Ok "docker compose tersedia"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail "git tidak ditemukan. Install Git dulu (dibutuhkan untuk OpenWA)."
}
Ok "git tersedia"

# ── 2. Submodule OpenWA ─────────────────────────────────────────────
$openwaDir = Join-Path $root "OpenWA"
$openwaCompose = Join-Path $openwaDir "docker-compose.yml"

if (-not $SkipOpenwa) {
    Step 2 "Siapkan OpenWA (submodule)"

    if (-not (Test-Path $openwaCompose)) {
        Warn "OpenWA/ kosong (submodule belum di-init) - mengambil dari GitHub..."
        git submodule update --init --recursive OpenWA 2>&1 | ForEach-Object { "    $_" }
        if (-not (Test-Path $openwaCompose)) {
            Fail "OpenWA masih kosong setelah submodule update. Cek koneksi/akses repo rmyndharis/OpenWA."
        }
    }
    Ok "OpenWA source ada (docker-compose.yml ditemukan)"
} else {
    Step 2 "OpenWA dilewati (-SkipOpenwa)"
}

# ── 3. .env WA-Bulk ─────────────────────────────────────────────────
Step 3 "Siapkan .env WA-Bulk"

$envPath = Join-Path $root ".env"
if (-not (Test-Path $envPath)) {
    if (-not (Test-Path ".env.example")) { Fail ".env.example tidak ada - repo tidak lengkap." }
    Copy-Item ".env.example" ".env"
    Ok ".env dibuat dari .env.example"
    Warn "Token & Session ID dikosongkan - isi lewat Dashboard WA-Bulk (menu Setup)"
    # Kosongkan placeholder supaya jelas belum diisi (bukan dianggap token valid)
    $t = Get-Content ".env" -Raw
    $t = $t -replace '(?m)^OPENWA_API_TOKEN=.*$', 'OPENWA_API_TOKEN='
    $t = $t -replace '(?m)^OPENWA_SESSION_ID=.*$', 'OPENWA_SESSION_ID='
    Set-Content ".env" $t -NoNewline
} else {
    Ok ".env sudah ada (tidak ditimpa)"
}

# ── 4. Engine Baileys untuk OpenWA ──────────────────────────────────
if (-not $SkipOpenwa) {
    Step 4 "Set engine OpenWA ke Baileys (hemat RAM ~750 MB)"

    # ENGINE_TYPE lewat .env OpenWA (paling andal: compose membacanya).
    $oenv = Join-Path $openwaDir ".env"
    $lines = @()
    if (Test-Path $oenv) { $lines = Get-Content $oenv }
    $kv = [ordered]@{
        "ENGINE_TYPE"                       = "baileys"
        "BAILEYS_BROWSER_NAME"              = "Chrome"
        "BAILEYS_MARK_ONLINE_ON_CONNECT"    = "false"
        "BAILEYS_SYNC_FULL_HISTORY"         = "false"
        "OPENWA_MEM_LIMIT"                  = $OpenwaMemLimit
    }
    foreach ($k in $kv.Keys) {
        $pattern = "^\s*$k\s*="
        $line = "$k=$($kv[$k])"
        if ($lines | Where-Object { $_ -match $pattern }) {
            $lines = $lines | ForEach-Object { if ($_ -match $pattern) { $line } else { $_ } }
        } else {
            $lines += $line
        }
    }
    # Set-Content menulis array satu-elemen-per-baris; hindari -join yang rapuh
    # terhadap escaping (pernah menghasilkan semua baris tergabung jadi satu).
    Set-Content -Path $oenv -Value $lines -Encoding UTF8
    Ok "OpenWA/.env diset: engine=baileys, mem_limit=$OpenwaMemLimit"

    Warn "Kalau ini pertama kali pakai Baileys: WAJIB scan QR ulang di http://localhost:2785"
}

# ── 5. Build ────────────────────────────────────────────────────────
if (-not $NoBuild) {
    Step 5 "Build image WA-Bulk (pertama kali ~2-3 menit)"
    docker compose build
    if ($LASTEXITCODE -ne 0) { Fail "docker compose build gagal." }
    Ok "Build selesai"
} else {
    Step 5 "Build dilewati (-NoBuild)"
}

# ── 6. Jalankan OpenWA dulu (WA-Bulk butuh dia) ─────────────────────
if (-not $SkipOpenwa) {
    Step 6 "Jalankan OpenWA"
    Push-Location $openwaDir
    docker compose up -d openwa-api
    $rc = $LASTEXITCODE
    Pop-Location
    if ($rc -ne 0) { Fail "OpenWA gagal start." }
    Ok "OpenWA container jalan"

    Write-Host "  Tunggu OpenWA sehat..." -NoNewline
    $openwaOk = $false
    for ($i = 1; $i -le 40; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:2785/api/health" -TimeoutSec 3 -UseBasicParsing
            if ($r.StatusCode -eq 200) { $openwaOk = $true; break }
        } catch { Start-Sleep -Milliseconds 750 }
    }
    if ($openwaOk) { Write-Host " OK" -ForegroundColor Green } else { Write-Host " WARN (belum sehat)" -ForegroundColor Yellow }
}

# ── 7. Jalankan WA-Bulk ─────────────────────────────────────────────
Step 7 "Jalankan WA-Bulk (UI :8501 + webhook :8502)"
docker compose up -d
if ($LASTEXITCODE -ne 0) { Fail "docker compose up gagal." }
Ok "Container wa-bulk jalan"

# ── 8. Verifikasi ───────────────────────────────────────────────────
Step 8 "Verifikasi"

# Deteksi port DARI container yang benar-benar jalan (jangan hardcode 8501/8502).
# Kalau ada docker-compose.override.yml atau mapping lain, port bisa berbeda -
# memeriksa port yang salah membuat installer melaporkan sukses palsu.
$containerName = (docker compose ps -q wa-bulk 2>$null | Select-Object -First 1)
if (-not $containerName) { $containerName = "wa-bulk" }
$uiPort = 8501; $whPort = 8502
foreach ($line in (docker port $containerName 2>$null)) {
    if ($line -match '8501/tcp -> .*:(\d+)') { $uiPort = [int]$Matches[1] }
    if ($line -match '8502/tcp -> .*:(\d+)') { $whPort = [int]$Matches[1] }
}
Ok "Port terdeteksi: UI=$uiPort, Webhook=$whPort"

$webOk = $false; $uiOk = $false
for ($i = 1; $i -le 40; $i++) {
    if (-not $webOk) {
        try { if ((Invoke-WebRequest "http://localhost:$whPort/health" -TimeoutSec 3 -UseBasicParsing).StatusCode -eq 200) { $webOk = $true } } catch {}
    }
    if (-not $uiOk) {
        try { if ((Invoke-WebRequest "http://localhost:$uiPort" -TimeoutSec 3 -UseBasicParsing).StatusCode -eq 200) { $uiOk = $true } } catch {}
    }
    if ($webOk -and $uiOk) { break }
    Start-Sleep -Milliseconds 750
}
if ($webOk) { Ok "Webhook  http://localhost:$whPort/health" } else { Warn "Webhook belum siap - cek: docker logs $containerName" }
if ($uiOk)  { Ok "Dashboard http://localhost:$uiPort" }       else { Warn "Dashboard belum siap - cek: docker logs $containerName" }

if (-not $SkipOpenwa) {
    try {
        $c = docker inspect openwa-api --format "{{.HostConfig.Memory}}" 2>$null
        if ($c) { Ok ("OpenWA RAM limit = {0:N0} MB" -f ([int64]$c / 1MB)) }
    } catch {}
}

# ── Ringkasan ───────────────────────────────────────────────────────
Write-Host ""
Write-Host "=============================================="
Write-Host " Selesai"
Write-Host "=============================================="
Write-Host ""
Write-Host "  Dashboard WA-Bulk : http://localhost:$uiPort"
Write-Host "  OpenWA            : http://localhost:2785"
Write-Host "  Webhook health    : http://localhost:$whPort/health"
Write-Host ""
Write-Host "  Langkah manual (sekali saja):" -ForegroundColor Yellow
Write-Host "   1. Buka http://localhost:2785 -> Sessions -> scan QR (Linked Devices)"
if (-not $SkipOpenwa) {
    Write-Host "   2. Buka http://localhost:$uiPort -> menu Setup -> isi Token + Session ID"
    Write-Host "      Token ada di OpenWA -> Settings, atau file .api-key"
}
Write-Host ""
Write-Host "  Perintah harian:"
Write-Host "   start : .\scripts\up.ps1"
Write-Host "   stop  : .\scripts\down.ps1"
Write-Host "   log   : docker logs wa-bulk -f"
Write-Host ""
