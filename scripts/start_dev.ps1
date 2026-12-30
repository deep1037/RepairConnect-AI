# RepairConnect AI 2.0 — Windows PowerShell Startup Script
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "1. Starting PostgreSQL 16 and MongoDB 7 via Docker Compose..." -ForegroundColor Cyan
docker compose up -d postgres mongodb
Start-Sleep -Seconds 5

if (-not (Test-Path "$Root\backend\.venv")) {
    Write-Host "2. Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv "$Root\backend\.venv"
    & "$Root\backend\.venv\Scripts\pip.exe" install -r "$Root\backend\requirements.txt"
}

Write-Host "3. Running Alembic migrations and seeding demo data..." -ForegroundColor Cyan
Push-Location "$Root\backend"
$env:PYTHONPATH = "."
& "$Root\backend\.venv\Scripts\alembic.exe" upgrade head
& "$Root\backend\.venv\Scripts\python.exe" -c "from app.db.postgres import get_session_factory; from app.db.seed import seed_database; db=get_session_factory()(); print(seed_database(db)); db.close()"
Pop-Location

if (-not (Test-Path "$Root\frontend\node_modules")) {
    Write-Host "4. Installing frontend npm packages..." -ForegroundColor Cyan
    Push-Location "$Root\frontend"
    npm install
    Pop-Location
}

Write-Host "5. Launching FastAPI backend (http://localhost:8000) and Vite frontend (http://localhost:5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; `$env:PYTHONPATH='.'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; npm run dev"
