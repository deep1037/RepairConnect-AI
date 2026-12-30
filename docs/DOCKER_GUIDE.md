# Docker Compose Deployment Guide

## Option A: Databases Only (Fastest for Local Dev)
```bash
docker compose up -d postgres mongodb
```

## Option B: Full Stack in Docker (PostgreSQL + MongoDB + FastAPI + Nginx React)
```bash
cp .env.example .env
docker compose --profile full up --build -d
```
Endpoints:
- **Frontend Dashboard (nginx):** http://localhost:3000
- **Backend FastAPI + Docs:** http://localhost:8000/docs
- **PostgreSQL 16:** `localhost:5432`
- **MongoDB 7:** `localhost:27017`

Check health:
```bash
docker compose --profile full ps
curl http://localhost:8000/api/v1/ready
```

Stop services (preserving volumes):
```bash
docker compose --profile full down
```
