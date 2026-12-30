@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    echo Python not found. Install Python 3.12 from python.org first.
    pause
    exit /b 1
)
py -3.12 -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
if not exist .env copy .env.example .env >nul
".venv\Scripts\python.exe" -m pytest -q || goto fail
echo.
echo Setup complete. Double-click start-windows.bat to launch.
pause
exit /b 0
:fail
echo Setup failed. Read the error above and README.md.
pause
exit /b 1
