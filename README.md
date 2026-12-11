# Archie's POS - Server

A quick-start developer guide for getting the project running locally.

## What this project is

This repo contains 0.5 of a full-stack POS application with:

- a Python API server in `server/`
- a React + TypeScript frontend in `client/`-> Repo: https://github.com/Zuberi04/Archies-Pos
- PostgreSQL + Redis services for app data and messaging
- local file-processing utilities for imported data and business operations
- package-manager for updating python env

## Prerequisites

Install before starting:

- Python 3.12+
- Node.js 20+
- npm
- Docker + Docker Compose (optional but recommended)
- Git

## Repository layout

```text
Pos-Server/
├── README.md
├── .gitignore
├──
|── main.py
│── requirements.txt
│── setup.py
│── Dockerfile
│── compose.yml
│── database/
│── services/
│── io_services/
│── r_services/
│── utils/
── ...
```

## 1) Backend quick start

From the repo root:

```bash
cd server
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Then run the API:

```bash
uvicorn main:s_app --host 0.0.0.0 --port 8000 --reload
```

Open:

- http://127.0.0.1:8000
- http://127.0.0.1:8000/docs

## 2) Docker quick start

From `server/`:

```bash
docker compose up --build
```

This starts:

- backend
- frontend
- Postgres
- Redis

## 4) Required environment variables

Create an environment file or export variables before running the backend if needed.

Example:

```bash
export DB_URL=pos
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export DB_HOST=localhost
export APP_BIND_ADDRESS=127.0.0.1
export APP_PORT=8000
export FRONTEND_PORT=8080
```

The project also supports local SQLite fallback during startup if PostgreSQL is not available.

## 5) Typical development workflow

### Run backend only

```bash
cd server
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Run everything with Docker

## 1) Collect submodule

Collect submodule from repo 'https://github.com/Zuberi04.git/Archies-Pos'

## 2) Run from Docker

```bash
cd server
docker compose up --build
```

## 6) Project generated folders

These are runtime/generated folders and should generally not be committed:

- `server/sys_logs/`
- `server/pos_data/`
- `server/data_logs/`
- `server/.venv/`
- `__pycache__/`
- `.pytest_cache/`
- `.mypy_cache/`

## 7) Common troubleshooting

### Dependency install issues

```bash
cd server
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Port already in use

Check which process is using the port and stop it, or change the port in the environment variables.

### DB connection errors

Verify your Postgres/Redis configuration is set correctly and that the service is running.

## 8) Useful commands

Backend:

```bash
cd server
source .venv/bin/activate
uvicorn main:app --reload
```

Docker:

```bash
docker compose up --build
docker compose down
```

## 9) Notes for contributors

- Keep backend dependency changes in `server/requirements.txt`
- Keep frontend dependency changes in `client/package.json`
- Prefer small feature-focused pull requests
- Validate the backend and frontend locally before submitting changes
