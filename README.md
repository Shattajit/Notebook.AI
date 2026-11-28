# Notebook.AI

A private research notebook that answers questions **only from your own documents**, with citations you can open. Everything runs locally and is free: PostgreSQL + pgvector, Ollama (local LLM), Sentence Transformers (local embeddings). No paid APIs.

- `backend/` FastAPI API + background worker (Python). `frontend/` Next.js app (TypeScript). Separate projects.
- Specs: `PROJECT_SPECIFICATION.md` (the product spec), `specs/` (constitution, API contracts, testing, security, roadmap).

## Features
Accounts (server-side sessions, CSRF) · notebooks · upload PDF/DOCX/TXT/Markdown · background ingestion (extract → chunk → embed) · hybrid retrieval (vector + full-text, reciprocal rank fusion) · streaming chat over SSE · verifiable citations that open the cited page/passage · prompt-injection defenses · light/dark themes · responsive layout.

## Run it locally (8 GB RAM, CPU only is fine)

**1. Secrets live outside the repo.** Create a folder, e.g. `C:/Users/you/.notebook-ai/`, with:
- `secrets.json` shaped like `backend/secrets.example.json` (`db_password`, `session_secret`)
- `db_password` – plain text, same value as `db_password` above (used by Postgres)

Put `SECRETS_DIR=C:/Users/you/.notebook-ai` in a git-ignored `.env` next to `docker-compose.yml`.

**2. Start the backend stack and pull the model (first run only).**
```
docker compose up -d --build
docker compose exec ollama ollama pull llama3.2:3b
```
The worker downloads the embedding model (~130 MB) on first start.

**3. Start the frontend.**
```
cd frontend
npm install
cp .env.example .env.local
npm run dev            # http://localhost:3000
```
(Or run it in Docker too: `docker compose --profile full up -d --build`.)

## Watch how it works (pipeline inspector)
Set `PIPELINE_INSPECTOR_ENABLED=true` (in the git-ignored root `.env`, then `docker compose up -d`). A "How it works" switch appears in the notebook header. With it on, uploading a file draws a tree of what the worker did (read, chunks, numbers, database), and every question draws a tree of the answer pipeline (numbers, two searches, merge, evidence check, prompt, AI, citations). Click any box to see its real data. It is off by default and records nothing when off.

## Switching models (no code changes)
Edit the environment, restart `api` and `worker`:
- LLM: `LLM_MODEL=qwen2.5:3b` (then `ollama pull qwen2.5:3b`).
- Embeddings: `EMBEDDING_MODEL` + `EMBEDDING_DIMENSIONS`. A different dimension needs a migration and re-indexing; the app refuses to start on a mismatch. After switching, re-measure `RETRIEVAL_MIN_SIMILARITY` with `docker compose exec worker python scripts/measure_similarity.py`.

## Tests
```
cd backend
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest -m "not integration"                       # unit tests, no services needed
SECRETS_FILE=<path> uv run pytest                          # + integration/eval (needs `docker compose up -d db`)

cd frontend
npm test && npm run typecheck && npm run lint             # unit + types + lint
npx playwright install chromium && npm run e2e            # real browser, needs the full stack running
```
Integration tests create and migrate a separate `notebook_ai_test` database; they never touch development data.

## Troubleshooting
- **`SECRETS_DIR` error from compose** – create the `.env` described above.
- **First answer is slow** – Ollama loads the model on first use (CPU: roughly 5–15 tokens/s for a 3B model).
- **"language model is not reachable / not installed"** – run the `ollama pull` step.
- **Port 5432/8000/3000 in use** – stop the other service or change the port mapping in `docker-compose.yml`.
- **429 "Too many attempts"** – auth endpoints are rate limited; raise `AUTH_RATE_LIMIT_ATTEMPTS` for local e2e runs.
