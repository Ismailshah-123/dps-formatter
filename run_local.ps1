<#
  Format a folder of exam papers on this computer. No Docker, no database.

      .\run_local.ps1                        papers\  ->  formatted\
      .\run_local.ps1 -In X -Out Y -Title "Mid-Year 2026-27 Class IX"

  The first run makes a .venv folder and installs two packages into it. After that it
  just runs. Nothing is sent anywhere: everything stays on this computer.
#>
param(
  [string]$In = "papers",
  [string]$Out = "formatted",
  [string]$Template = "dps_senior_v1",
  [string]$Profile = "",
  [string]$Title = ""
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSCommandPath)

$py = $null
foreach ($c in @("py", "python", "python3")) {
  if (Get-Command $c -ErrorAction SilentlyContinue) { $py = $c; break }
}
if (-not $py) {
  Write-Host "Python was not found." -ForegroundColor Red
  Write-Host "Install Python 3.12 or newer from https://www.python.org/downloads/"
  Write-Host 'During setup tick "Add python.exe to PATH", then open a new window and try again.'
  exit 1
}

if (-not (Test-Path ".venv")) {
  Write-Host "First run: setting up (about a minute)..." -ForegroundColor Cyan
  & $py -m venv .venv
  & .\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
  & .\.venv\Scripts\python.exe -m pip install --quiet -r requirements-desktop.txt
  Write-Host "Setup done." -ForegroundColor Green
}

if (-not (Test-Path $In)) {
  New-Item -ItemType Directory -Path $In | Out-Null
  Write-Host "Made a '$In' folder. Put your .docx papers in it and run this again." -ForegroundColor Yellow
  exit 1
}

$cmd = @("scripts\format_folder.py", "--in", $In, "--out", $Out)
if ($Profile) { $cmd += @("--profile", $Profile) } else { $cmd += @("--template", $Template) }
if ($Title)   { $cmd += @("--title", $Title) }

& .\.venv\Scripts\python.exe @cmd
$code = $LASTEXITCODE
Write-Host ""
if ($code -eq 0) { Write-Host "All papers passed every check." -ForegroundColor Green }
elseif ($code -eq 2) { Write-Host "Some papers need checking in Word (see needs_review\)." -ForegroundColor Yellow }
else { Write-Host "Some papers could not be formatted (see summary.csv)." -ForegroundColor Red }
exit $code
