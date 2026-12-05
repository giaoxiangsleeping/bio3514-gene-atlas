$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

# A random Compose project and data volume keep this check separate from the user's database.
$project = 'bio3514-rebuild-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$envFile = Join-Path $env:TEMP ($project + '.env')
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
$secret = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$oldValues = @{}
$keys = @('POSTGRES_PORT', 'POSTGRES_PASSWORD', 'DB_READER_PASSWORD', 'DB_AUTH_PASSWORD', 'DB_SETS_PASSWORD', 'FLASK_SECRET_KEY', 'MAINTAINER_PASSWORD', 'DATABASE_URL')
foreach ($key in $keys) { $oldValues[$key] = [Environment]::GetEnvironmentVariable($key, 'Process') }
try {
    $env:POSTGRES_PORT = "$port"
    $env:POSTGRES_PASSWORD = $secret
    $env:DB_READER_PASSWORD = $secret + 'a'
    $env:DB_AUTH_PASSWORD = $secret + 'b'
    $env:DB_SETS_PASSWORD = $secret + 'c'
    $env:FLASK_SECRET_KEY = $secret + 'd'
    $env:MAINTAINER_PASSWORD = $secret + 'e'
    $env:DATABASE_URL = "postgresql://bio3514_admin:${secret}@127.0.0.1:${port}/bio3514"
    @("POSTGRES_PASSWORD=$secret", "POSTGRES_PORT=$port") | Set-Content -Encoding utf8 $envFile
    docker compose -p $project --env-file $envFile up -d
    if ($LASTEXITCODE -ne 0) { throw 'Could not start temporary database.' }
    $ready = $false
    for ($i = 0; $i -lt 45; $i++) {
        docker compose -p $project --env-file $envFile exec -T db pg_isready -U bio3514_admin -d bio3514 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'Temporary database did not become ready.' }
    foreach ($script in @('backend/setup_reader.py', 'backend/setup_auth.py', 'backend/setup_sets.py')) {
        .\.venv\Scripts\python.exe $script
        if ($LASTEXITCODE -ne 0) { throw "Setup failed: $script" }
    }
    foreach ($snapshot in @('data/snapshot.json.gz', 'data/snapshot_audited.json.gz')) {
        .\.venv\Scripts\python.exe backend/import_snapshot.py --snapshot $snapshot
        if ($LASTEXITCODE -ne 0) { throw "Import failed: $snapshot" }
    }
    .\.venv\Scripts\python.exe tests/check_rebuild_result.py
    if ($LASTEXITCODE -ne 0) { throw 'Rebuild verification failed.' }
    foreach ($script in @('tests/test_read_api.py', 'tests/test_auth.py')) {
        .\.venv\Scripts\python.exe $script
        if ($LASTEXITCODE -ne 0) { throw "Acceptance test failed: $script" }
    }
} finally {
    docker compose -p $project --env-file $envFile down -v --remove-orphans
    Remove-Item -LiteralPath $envFile -ErrorAction SilentlyContinue
    foreach ($key in $keys) { [Environment]::SetEnvironmentVariable($key, $oldValues[$key], 'Process') }
}
