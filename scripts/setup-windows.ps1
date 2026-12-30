# One-time setup on Windows. Run from the repo root in PowerShell:
#   powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
# Needs: Python 3.12+, Node 20+, and either Docker Desktop (running) or a cloud
# Postgres URL with pgvector set as DATABASE_URL in .env.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Native commands don't stop the script on failure by themselves, so check each one.
function Run([string]$what, [scriptblock]$cmd) {
    Write-Host "-> $what"
    & $cmd
    if ($LASTEXITCODE -ne 0) { Write-Host "Failed: $what" -ForegroundColor Red; exit 1 }
}

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "Created .env from .env.example" }

$usesLocalDb = [bool](Get-Content ".env" | Select-String "^DATABASE_URL=.*@localhost")
if ($usesLocalDb) {
    docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Docker Desktop is not running. Open it, wait for 'Engine running', then run this script again." -ForegroundColor Yellow
        Write-Host "Or put a Neon/Supabase Postgres URL in .env as DATABASE_URL and run again." -ForegroundColor Yellow
        exit 1
    }
    Run "Starting Postgres" { docker compose up -d --wait db }
}

Set-Location "$root\apps\api"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    # Prefer the "py" launcher; plain "python" can be the Microsoft Store stub.
    if (Get-Command py -ErrorAction SilentlyContinue) { Run "Creating virtual environment" { py -3 -m venv .venv } }
    else { Run "Creating virtual environment" { python -m venv .venv } }
}
$python = ".\.venv\Scripts\python.exe"
Run "Installing Python packages" { & $python -m pip install -e ".[dev]" --quiet }
Run "Creating tables" { & $python -m app.db.migrate }
Run "Loading the Rule Ledger" { & $python -m app.ledger.ingest }
Run "Running tests" { & $python -m pytest -q }

Set-Location "$root\apps\web"
Run "Installing web packages" { npm install --no-fund --no-audit }

Set-Location $root
Write-Host ""
Write-Host "Setup done. In VS Code: Ctrl+Shift+P, 'Developer: Reload Window'." -ForegroundColor Green
Write-Host "API:  cd apps\api; .\.venv\Scripts\activate; uvicorn app.main:app --reload"
Write-Host "Web:  cd apps\web; npm run dev    then open http://localhost:5173"
