# Windows 11 + VS Code Installation Guide

## Prerequisites
- **Python 3.12+** (`winget install Python.Python.3.12`)
- **Node.js 22 LTS** (`winget install OpenJS.NodeJS.LTS`)
- **Git** (`winget install Git.Git`)
- **Docker Desktop** with WSL2 backend (`winget install Docker.DockerDesktop`)

## One-Command Startup (PowerShell / CMD)
```powershell
git clone https://github.com/deep1037/RepairConnect-AI.git
cd RepairConnect-AI
Copy-Item .env.example .env
.\scripts\start_dev.ps1
```
(Or double-click `scripts\start_dev.bat` in Windows Explorer!)

## Manual Step-by-Step in VS Code Terminal
1. Start PostgreSQL 16 & MongoDB 7:
   ```powershell
   docker compose up -d postgres mongodb
   ```
2. Set up the Python backend:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   $env:PYTHONPATH = "."
   python -c "from app.db.postgres import get_session_factory; from app.db.seed import seed_database; db=get_session_factory()(); print(seed_database(db)); db.close()"
   uvicorn app.main:app --reload --port 8000
   ```
3. In a second VS Code terminal, start the React frontend:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
4. Open:
   - Dashboard: http://localhost:5173
   - FastAPI Swagger Docs: http://localhost:8000/docs
   - Health Diagnostics: http://localhost:8000/api/v1/ready

## Optional Live LLM & LangSmith
Edit `.env` (never commit `.env`!):
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
LANGCHAIN_TRACING_V2=true
LANGSMITH_API_KEY=your_langsmith_key_here
```
Leave defaults as `LLM_PROVIDER=offline` to run 100% free with zero API keys.
