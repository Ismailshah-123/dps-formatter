$ErrorActionPreference = 'Stop'

function Read-DotEnvValue([string]$Name) {
    $line = Get-Content '.env' | Where-Object { $_ -match "^$Name=" } | Select-Object -First 1
    if (-not $line) { throw "Missing $Name in .env" }
    return $line.Substring($Name.Length + 1).Trim()
}

Write-Host '1/5 Validating Docker Compose configuration...'
docker compose config --quiet

Write-Host '2/5 Building and starting services...'
docker compose up --build -d

Write-Host '3/5 Waiting for API readiness...'
$deadline = (Get-Date).AddMinutes(3)
do {
    docker compose ps
    try {
        $health = Invoke-RestMethod 'http://localhost:8000/health/ready' -TimeoutSec 4
        if ($health.status -eq 'ok' -and $health.database -eq 'up') { break }
    } catch { Start-Sleep -Seconds 5 }
    if ((Get-Date) -gt $deadline) { throw 'API did not become ready. Inspect: docker compose logs --tail=200 migrate api postgres' }
} while ($true)

Write-Host '4/5 Running isolated PostgreSQL tenant/RLS integration tests...'
$env:EXAM_TEST_OWNER_URL = Read-DotEnvValue 'EXAM_TEST_OWNER_URL'
$env:EXAM_TEST_APP_URL = Read-DotEnvValue 'EXAM_TEST_APP_URL'
python -m pytest -q -p no:cacheprovider -m pg
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL integration tests failed. Do not treat backend as verified.' }

Write-Host '5/5 Capturing service status and recent logs...'
docker compose ps
docker compose logs --tail=100 migrate api worker-docx redis clamav
Write-Host 'Stack readiness and PostgreSQL RLS tests passed. DOCX end-to-end upload/worker/download must still be exercised with a synthetic document.' -ForegroundColor Green
