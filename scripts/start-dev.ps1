$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
}

docker compose up -d
Write-Host ""
Write-Host "Frontend:  http://localhost:3847" -ForegroundColor Green
Write-Host "Backend:   http://localhost:8847" -ForegroundColor Green
Write-Host "API docs:  http://localhost:8847/docs" -ForegroundColor Green
Write-Host "Run .\scripts\health-check.ps1 to verify."
