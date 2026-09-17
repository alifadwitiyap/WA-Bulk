# WA-Bulk UP - start WA-Bulk + OpenWA sekaligus (Windows) — path dinamis
$ErrorActionPreference = "Continue"
$PSNativeCommandUseErrorActionPreference = $false

function Ok($m){ Write-Host "OK: $m" -ForegroundColor Green }
function Info($m){ Write-Host "INFO: $m" -ForegroundColor Cyan }
function Warn($m){ Write-Host "WARN: $m" -ForegroundColor Yellow }

$projectRoot = (Resolve-Path "$PSScriptRoot/..").Path
$openwaCompose = Join-Path $projectRoot "OpenWA/docker-compose.yml"

# 1) OpenWA dulu
if (Test-Path $openwaCompose) {
    Info "Start OpenWA ($openwaCompose)..."
    docker compose -f $openwaCompose up -d
    $openwaOk = $false
    for ($i=1; $i -le 30; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:2785/api/health" -TimeoutSec 5 -UseBasicParsing
            if ($r.StatusCode -eq 200){ $openwaOk=$true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if ($openwaOk){ Ok "OpenWA http://localhost:2785 ok" } else { Warn "OpenWA belum ready - cek docker ps, mungkin butuh 15s lagi" }
} else {
    Warn "OpenWA compose tidak ditemukan di $openwaCompose - skip OpenWA auto-start"
}

# 2) WA-Bulk
Info "Start WA-Bulk..."
Set-Location $projectRoot
if (!(Test-Path ".env")) {
    if (Test-Path ".env.example"){ Copy-Item ".env.example" ".env"; Warn ".env di-copy dari .env.example - edit token/session jika perlu" }
}
docker compose build
docker compose up -d
$webhookOk = $false
$streamlitOk = $false
for ($i=1; $i -le 30; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8502/health" -TimeoutSec 5 -UseBasicParsing
        if ($r.StatusCode -eq 200){ $webhookOk=$true }
    } catch { Start-Sleep -Milliseconds 500 }
    try {
        $r2 = Invoke-WebRequest -Uri "http://localhost:8501" -TimeoutSec 5 -UseBasicParsing
        if ($r2.StatusCode -eq 200){ $streamlitOk=$true }
    } catch { Start-Sleep -Milliseconds 500 }
    if ($webhookOk -and $streamlitOk){ break }
}
if ($webhookOk){ Ok "WA-Bulk webhook 8502 ok" } else { Warn "webhook belum ok - docker logs wa-bulk" }
if ($streamlitOk){ Ok "WA-Bulk UI http://localhost:8501 200" } else { Warn "UI belum ok" }

Write-Host ""
Ok "Selesai. Buka http://localhost:8501 lalu Setup (paling bawah) > Cek Koneksi Lengkap"
Write-Host "  OpenWA Dashboard: http://localhost:2785"
Write-Host "  Logs WA-Bulk: docker logs wa-bulk -f"
Write-Host "  Logs OpenWA : docker logs openwa-api --tail 50  (nama lihat docker ps)"
Write-Host "  Stop semua : .\scripts\down.ps1  atau  docker compose down"

# 3) Buka browser ke 2 halaman
Info "Membuka browser..."
try { Start-Process "http://localhost:8501" } catch { Warn "Gagal buka browser WA-Bulk: $_" }
Start-Sleep -Milliseconds 500
try { Start-Process "http://localhost:2785" } catch { Warn "Gagal buka browser OpenWA: $_" }
Ok "Browser dibuka: WA-Bulk (8501) & OpenWA (2785)"
