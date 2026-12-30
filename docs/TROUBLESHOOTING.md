# Troubleshooting Guide

- **Port `5432` or `27017` already in use:** Stop local Postgres/Mongo services or adjust `POSTGRES_PORT` / compose port mapping in `.env`.
- **`EmailStr` / `.local` validation errors:** Resolved — `LoginRequest` and `RegisterRequest` accept `.local` development domains.
- **`psycopg` connection refused on startup:** Ensure `docker compose ps` shows `repairconnect-postgres` as `(healthy)` before running `alembic upgrade head`.
- **Microphone button reports unsupported:** Web Speech API (`SpeechRecognition`) is supported primarily in Chrome/Edge over `localhost` or HTTPS. Full text chat and DTMF keypad (`1`, `2`, `3`, `7`, `No Answer`) always work as fallback.
- **LangSmith traces show `local_only`:** Set `LANGCHAIN_TRACING_V2=true` and `LANGSMITH_API_KEY` in `.env` and restart the backend to stream live traces to LangSmith Cloud.
- **PowerShell script execution policy error on Windows:** Run `powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1` or use `scripts\start_dev.bat`.
