$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "Checking backend /health ..."
try {
  $h = Invoke-RestMethod -Uri "http://localhost:8847/health" -TimeoutSec 5
  Write-Host ("Backend status: {0} (db ok={1}, redis={2})" -f $h.status, $h.database.ok, $h.redis)
} catch {
  Write-Host "Backend health FAILED: $_" -ForegroundColor Red
  exit 1
}

Write-Host "Checking frontend ..."
try {
  $r = Invoke-WebRequest -Uri "http://localhost:3847/login" -TimeoutSec 5
  Write-Host ("Frontend HTTP {0}" -f $r.StatusCode)
} catch {
  Write-Host "Frontend check FAILED: $_" -ForegroundColor Red
  exit 1
}

Write-Host "Health checks passed." -ForegroundColor Green
