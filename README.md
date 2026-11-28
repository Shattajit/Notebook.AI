# Notebook.AI

Local, free, source-grounded research notebook (RAG). See `PROJECT_SPECIFICATION.md` and `specs/`.

- `backend/` FastAPI API (+ worker later). `frontend/` Next.js app. Separate projects.
- **Secrets never live in this repo.** Create a JSON file outside it (shape: `backend/secrets.example.json`) and set `SECRETS_FILE` to its path. Hosted: use the platform's secret store as env vars.

## Backend
```
cd backend
uv sync
uv run pytest -m "not integration"
uv run ruff check . && uv run ruff format --check .
SECRETS_FILE=<path> uv run uvicorn app.main:app --reload
```
## Frontend
```
cd frontend
npm install
cp .env.example .env.local
npm test && npm run typecheck && npm run lint
npm run dev
```
## Docker (db + api)
`SECRETS_DIR=<folder with secrets.json and a db_password file> docker compose up --build`
