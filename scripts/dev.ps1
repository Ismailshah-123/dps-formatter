# Windows 11 / PowerShell dev helper (works with Docker Desktop + WSL2 or a local venv).
# Usage:  .\scripts\dev.ps1 install | lint | test | api | web | up | down
param([Parameter(Position = 0)][string]$Task = "test")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
switch ($Task) {
  "install" { python -m venv .venv; .\.venv\Scripts\python -m pip install -e ".[dev]" }
  "lint"    { .\.venv\Scripts\ruff check . ; .\.venv\Scripts\mypy packages/docx_engine/src --ignore-missing-imports }
  "test"    { .\.venv\Scripts\python -m pytest tests -q }
  "api"     { Set-Location apps\api; $env:PYTHONPATH = "."; ..\..\.venv\Scripts\uvicorn app.main:create --factory --reload --port 8000 }
  "web"     { Set-Location apps\web; npm install; npm run dev }
  "up"      { docker compose up --build }
  "down"    { docker compose down }
  default   { Write-Error "Unknown task '$Task'" }
}
