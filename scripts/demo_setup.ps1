# Local demo on one Windows PC (Docker Desktop must be running).
# Purpose: create .env with fresh random secrets (only if it does not exist yet), build and
# start the stack, and print the address and the one-time organisation setup token.
# Usage (PowerShell, in the project folder):  .\scripts\demo_setup.ps1        # set up + start
#                                             .\scripts\demo_setup.ps1 stop   # stop the demo
# Security: development mode, no school e-mail/network locks (demo only). Secrets stay in
# .env on this PC and are never printed except the setup token. Use synthetic papers.
param([Parameter(Position = 0)][string]$Task = "start")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if ($Task -eq "stop") { docker compose down; exit 0 }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Error "Docker Desktop is not running. Start it, wait for 'Engine running', then run this again." }
function New-Secret([int]$bytes = 36) {
  $b = New-Object byte[] $bytes
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  return ([Convert]::ToBase64String($b) -replace '[+/=]', '').Substring(0, 40)
}
if (-not (Test-Path .env)) {
  $s1 = New-Secret; $s2 = New-Secret; $s3 = New-Secret; $key = (New-Secret 64) + (New-Secret 64); $tok = New-Secret
  $env_text = (Get-Content .env.example -Raw) `
    -replace 'REPLACE_WITH_RANDOM_SECRET_1', $s1 -replace 'REPLACE_WITH_RANDOM_SECRET_2', $s2 `
    -replace 'REPLACE_WITH_RANDOM_SECRET_3', $s3 -replace 'REPLACE_WITH_RANDOM_64_CHAR_SECRET', $key `
    -replace 'REPLACE_WITH_RANDOM_SETUP_TOKEN', $tok `
    -replace '(?m)^EXAM_ALLOWED_EMAIL_DOMAINS=.*$', 'EXAM_ALLOWED_EMAIL_DOMAINS=[]' `
    -replace '(?m)^EXAM_ALLOWED_NETWORKS=.*$', 'EXAM_ALLOWED_NETWORKS=[]'
  [IO.File]::WriteAllText((Join-Path (Get-Location) ".env"), $env_text)
  Write-Host "Created .env with new random secrets."
}
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { Write-Error "docker compose failed; see the messages above." }
Write-Host "Waiting for the app to start..."
for ($i = 0; $i -lt 60; $i++) {
  try { if ((Invoke-WebRequest -UseBasicParsing http://localhost:3000/health/live -TimeoutSec 3).StatusCode -eq 200) { break } } catch {}
  Start-Sleep -Seconds 5
}
$token = ((Get-Content .env | Where-Object { $_ -like 'EXAM_BOOTSTRAP_TOKEN=*' }) -split '=', 2)[1]
Write-Host ""
Write-Host "Demo is running:  http://localhost:3000"
Write-Host "First visit: choose 'Set up organisation' and paste this one-time setup token:"
Write-Host "  $token"
