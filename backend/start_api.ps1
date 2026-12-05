$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$settings = @{}
Get-Content .env | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' } | ForEach-Object {
    $parts = $_ -split '=', 2
    $settings[$parts[0]] = $parts[1]
}
if (-not $settings.DB_READER_PASSWORD) { throw 'Missing DB_READER_PASSWORD in .env; configure the reader first.' }
if (-not $settings.DB_AUTH_PASSWORD -or -not $settings.FLASK_SECRET_KEY) { throw 'Missing authentication settings in .env.' }
if (-not $settings.DB_SETS_PASSWORD) { throw 'Missing DB_SETS_PASSWORD in .env.' }
try {
    $env:DB_READER_PASSWORD = $settings.DB_READER_PASSWORD
    $env:DB_AUTH_PASSWORD = $settings.DB_AUTH_PASSWORD
    $env:DB_SETS_PASSWORD = $settings.DB_SETS_PASSWORD
    $env:FLASK_SECRET_KEY = $settings.FLASK_SECRET_KEY
    $env:POSTGRES_PORT = $settings.POSTGRES_PORT
    .\.venv\Scripts\python.exe backend\app.py
} finally {
    Remove-Item Env:DB_READER_PASSWORD,Env:DB_AUTH_PASSWORD,Env:DB_SETS_PASSWORD,Env:FLASK_SECRET_KEY,Env:POSTGRES_PORT -ErrorAction SilentlyContinue
}
