# Windows 11 / PowerShell dev helper (works with Docker Desktop + WSL2 or a local venv).
# Usage:  .\scripts\dev.ps1 install | lint | test | api | web | up | down
# No Docker on this computer? See docs/RUN_WITHOUT_DOCKER.md and run_local.ps1:
# the formatting engine runs on its own, with no database and no queue.
param([Parameter(Position = 0)][string]$Task = "test")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
switch ($Task) {
  "install" { python -m venv .venv; .\.venv\Scripts\python -m pip install -e ".[dev]" }
  "lint"    { .\.venv\Scripts\ruff check . ; .\.venv\Scripts\mypy packages/docx_engine/src --ignore-missing-imports }
  "test"    { .\.venv\Scripts\python -m pytest tests -q }
  "api"     { Set-Location apps\api; $env:PYTHONPATH = "."; ..\..\.venv\Scripts\uvicorn app.main:create --factory --reload --port 8000 }
  "web"     { Set-Location frontend; npm install; npm run dev }
  "up"      { docker compose up --build }
  "down"    { docker compose down }
  default   { Write-Error "Unknown task '$Task'" }
}
