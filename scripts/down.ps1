# WA-Bulk DOWN - stop WA-Bulk + OpenWA (dynamic path) — langsung matiin keduanya tanpa nanya
$ErrorActionPreference = "Continue"
$PSNativeCommandUseErrorActionPreference = $false
$projectRoot = (Resolve-Path "$PSScriptRoot/..").Path
$openwaCompose = Join-Path $projectRoot "OpenWA/docker-compose.yml"
Write-Host "INFO: Stop WA-Bulk..." -ForegroundColor Cyan
Set-Location $projectRoot
docker compose down --timeout 30
if (Test-Path $openwaCompose) {
    Write-Host "INFO: Stop OpenWA..." -ForegroundColor Cyan
    docker compose -f $openwaCompose down --timeout 30
    Write-Host "OK: OpenWA stopped" -ForegroundColor Green
}
Write-Host "OK: Semua container stopped (volume tetap, data tidak hilang)" -ForegroundColor Green
Write-Host "  Hapus data total: docker volume rm wa-bulk_wa_data wa-bulk_wa_logs openwa_openwa-data  (hati-hati!)"
