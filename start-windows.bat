@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run setup-windows.bat first.
    pause
    exit /b 1
)
echo Starting RepairConnect AI 2.0 API and React console...
start "RepairConnect API" cmd /k "cd /d %~dp0 && .venv\Scripts\python.exe -m api"
start "RepairConnect React Console" cmd /k "cd /d %~dp0frontend && npm run dev -- --host 127.0.0.1"
echo.
echo New frontend: http://localhost:8501
echo API documentation: http://localhost:8000/docs
echo Original assignment dashboard remains at: http://localhost:8501
pause
