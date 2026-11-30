# IndianOptionsIntelligence — Windows setup (Milestone 1)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "== IndianOptionsIntelligence setup ==" -ForegroundColor Cyan

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "ERROR: Docker Desktop is required. Install it, then re-run." -ForegroundColor Red
  exit 1
}

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created .env from .env.example — edit JWT_SECRET_KEY and passwords." -ForegroundColor Yellow
} else {
  Write-Host ".env already exists"
}

Write-Host "Building images (first run may take several minutes)..."
docker compose build
Write-Host "Setup complete. Run .\scripts\start-dev.ps1" -ForegroundColor Green
