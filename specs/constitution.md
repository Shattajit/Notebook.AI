# Constitution — Notebook.AI

Source of truth: `../PROJECT_SPECIFICATION.md`. This file records binding decisions and project-wide rules. Changes require explicit approval.

## 1. Principles
1. Everything is free and local. No paid APIs, services or hosted tiers are required.
2. Backend-centric: every decision (auth, ownership, validation, RAG, citations, status, errors) is made by the backend. The frontend only renders and gathers input. Frontend validation (Zod) is UX only; the backend is authoritative. No business logic in Next.js Server Actions or route handlers.
3. Spec first: no feature is implemented before its spec is approved.
4. No fake functionality: nothing is presented as done unless it works and is tested.

## 2. Zero hardcoding
- All tunables live in typed configuration (Pydantic Settings, loaded from environment variables) with documented defaults in `.env.example`. No secrets in the repo.
- Configurable, at minimum: LLM provider and model name, embedding provider, model name and dimensions, Ollama base URL, chunk size and overlap, retrieval top-k and RRF constants, context size (`num_ctx`), max upload size, allowed file types, session TTL, rate limits, worker concurrency, retry limits, storage path, CORS origins, log level.
- Frontend reads its API base URL and feature limits from environment or from a backend config endpoint. No magic strings or numbers in code; use named constants or config.

## 2a. Secrets
- No secrets, API keys, passwords or tokens in the repository, ever (including `.env`, Docker Compose files, tests and docs). `.gitignore` blocks `.env*` and `*secrets*.json`.
- Hosted/CI: secrets come from the free hosting or pipeline's secret store (e.g. GitHub Actions secrets, the host's environment-variable settings) and are injected as environment variables at deploy time.
- Local: secrets are read from a JSON file kept outside the repo (e.g. `~/.notebook-ai/secrets.json`). Its location is given only through an environment variable (`SECRETS_FILE`); the path is not hardcoded.
- Precedence: environment variables override the local file. The app fails fast at startup with a clear message if a required secret is missing.
- The repo may contain `secrets.example.json` with placeholder keys only (no real values) to document the expected shape.
- Secret values are never logged and never sent to the LLM.

## 3. Model switching
- LLM and embeddings are accessed only through provider interfaces (`LLMProvider`, `EmbeddingProvider`). Business logic never names a concrete model.
- Switching the LLM is a config change only (e.g. `LLM_MODEL=llama3.2:3b` -> `qwen2.5:3b`). No code or migration needed.
- Embedding dimension is part of the schema. The system records the model name and dimension used per chunk. Starting with a different dimension than the stored one must fail fast with a clear error and point to the re-index procedure (explicit migration + re-embedding).
- Defaults (8 GB RAM, CPU only): LLM `llama3.2:3b` via Ollama; embeddings `BAAI/bge-small-en-v1.5` (384 dims) via Sentence Transformers.

## 4. Approved decisions
| Topic | Decision |
|---|---|
| Stack | As in spec section 4 (unchanged) |
| Architecture | Modular monolith, API process + worker process |
| Module depth | Full Clean Architecture for Ingestion, Knowledge, Conversations; lighter structure (use cases + repositories, no ceremony) for Identity, Notebooks, Sources |
| Job queue | Postgres-backed (`SELECT ... FOR UPDATE SKIP LOCKED`); no new infrastructure |
| Sessions | Server-side sessions in Postgres, HttpOnly cookie, CSRF protection |
| Retrieval floor | `RETRIEVAL_MIN_SIMILARITY` is calibrated per embedding model (bge-small: 0.40) |
| Prompt injection | Instruction-like sentences in sources are quarantined before prompting (see architecture/security.md) |
| Redis | Not used in MVP. If added later: self-hosted free Valkey/Redis behind an interface (cache, rate limiter) |
| Resource budget | Target 8 GB RAM, no GPU. One worker, concurrency 1, `mem_limit` on containers, 10 MB default upload cap (configurable) |
| Frontend dev | `next dev` outside Docker is allowed to save memory |

## 5. Open items (to resolve in Phase 0 docs)
- Processing job table and retry fields.
- Document preview approach for DOCX/TXT/Markdown citations.
- Citation emission in SSE (inline vs after generation).
- OCR for scanned PDFs: out of MVP scope unless approved.
- Auth cookie setup across frontend/backend origins (reverse proxy vs same-site).
