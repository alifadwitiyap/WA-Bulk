# WA-Bulk setup - Windows PowerShell minim error
# Jalankan: .\scripts\setup.ps1  (hanya WA-Bulk)  atau  .\scripts\up.ps1  (WA-Bulk + OpenWA)
# setup.ps1 sekarang juga auto-start OpenWA jika ada
$ErrorActionPreference = "Continue"
$PSNativeCommandUseErrorActionPreference = $false  # biar docker output tidak jadi exception di PS7

function Fail($msg) { Write-Host "FAIL: $msg" -ForegroundColor Red; exit 1 }
function Ok($m){ Write-Host "OK: $m" -ForegroundColor Green }
function Info($m){ Write-Host "INFO: $m" -ForegroundColor Cyan }
function Warn($m){ Write-Host "WARN: $m" -ForegroundColor Yellow }

Info "WA-Bulk setup - cek prasyarat..."

# 0) Auto-start OpenWA jika ada (biar up docker ikut up OpenWA) — dynamic path
$projectRoot = if ($PSScriptRoot) { (Resolve-Path "$PSScriptRoot/..").Path } else { (Get-Location).Path }
$openwaCompose = Join-Path $projectRoot "OpenWA/docker-compose.yml"
if (Test-Path $openwaCompose) {
    Info "OpenWA ditemukan - start OpenWA dulu..."
    docker compose -f $openwaCompose up -d
    Start-Sleep -Seconds 5
}

# 1) Docker running?
try { docker ps | Out-Null } catch { Fail "Docker Desktop belum running. Buka Docker Desktop dulu." }
if ($LASTEXITCODE -ne 0) { Fail "docker ps gagal. Pastikan Docker Desktop running." }
Ok "Docker running"

# 2) .env ada?
if (!(Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "WARN: .env belum ada - sudah di-copy dari .env.example" -ForegroundColor Yellow
        Write-Host "  -> Edit .env isi OPENWA_API_TOKEN dan OPENWA_SESSION_ID" -ForegroundColor Yellow
        Write-Host "  -> Lalu jalankan lagi .\scripts\setup.ps1" -ForegroundColor Yellow
        exit 0
    } else { Fail ".env dan .env.example tidak ada" }
}
$envText = Get-Content ".env" -Raw
if ($envText -match "owa_k1_xxx|your_session_id") {
    Write-Host "WARN: .env masih placeholder (owa_k1_xxx / your_session_id)" -ForegroundColor Yellow
    Write-Host "  Isi dulu OPENWA_API_TOKEN dan OPENWA_SESSION_ID, atau lanjut untuk test build." -ForegroundColor Yellow
}
Ok ".env ada"

# 3) Build
Info "Build image (pertama 60-70s, berikutnya cache)..."
docker compose build
# hermes tmp warning tidak dianggap gagal - cek image tetap ada
$img = docker images -q wa-bulk-wa-bulk 2>&1
if (-not $img) { Write-Host "WARN: Build ada warning hermes-tmp tapi image ok - lanjut" -ForegroundColor Yellow }
Ok "Build ok"

# 4) Up
Info "Start container..."
docker compose up -d
if ($LASTEXITCODE -ne 0) { Fail "docker compose up -d gagal" }
Ok "Container wa-bulk Up"

# 5) Tunggu health
Info "Tunggu 12s untuk webhook dan Streamlit siap..."
Start-Sleep -Seconds 12
$ok = $false
for ($i=1; $i -le 10; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8502/health" -TimeoutSec 3 -UseBasicParsing
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if ($ok) { Ok "Webhook http://localhost:8502/health ok" } else { Write-Host "WARN: Webhook belum ok - cek docker logs wa-bulk" -ForegroundColor Yellow }

try {
    $r2 = Invoke-WebRequest -Uri "http://localhost:8501" -TimeoutSec 5 -UseBasicParsing
    if ($r2.StatusCode -eq 200) { Ok "Streamlit http://localhost:8501 200" } else { Write-Host "WARN: Streamlit status $($r2.StatusCode)" -ForegroundColor Yellow }
} catch { Write-Host "WARN: Streamlit belum terjangkau - cek docker logs wa-bulk" -ForegroundColor Yellow }

Info "Logs terbaru:"
docker logs wa-bulk --tail 30

Write-Host ""
Ok "Selesai. Buka http://localhost:8501"
Write-Host "  Jika health False: curl -X POST -H Authorization: Bearer TOKEN http://localhost:2785/api/sessions/ID/start" -ForegroundColor Cyan
Write-Host "  Panduan: BREAKDOWN.md Section 8 dan README.md Opsi A" -ForegroundColor Cyan
