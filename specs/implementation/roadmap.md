# Implementation Roadmap

Backend and frontend are separate projects (`backend/`, `frontend/`) built in lockstep, phase by phase. Each phase ends with passing tests and your approval. Phases follow `PROJECT_SPECIFICATION.md` section 20.

| Phase | Backend | Frontend | Status |
|---|---|---|---|
| 1 Foundation | App factory, typed config + secrets, JSON logging, request IDs, error format, health, Alembic, Docker | Next.js, env config, API client, Vitest | Done |
| 2 Auth + Notebooks | Sessions, CSRF, rate limit, notebook CRUD, ownership | Auth screens, dashboard, search, rename/delete | Done |
| 3 Documents | Upload validation, storage, status, retry, preview, file serving | Sources panel, upload progress, status polling | Done |
| 4 RAG ingestion | Extraction, chunking, local embeddings, pgvector, worker with retries/claiming | Processing indicators | Done |
| 5 Retrieval + chat | Hybrid retrieval (RRF), Ollama, SSE streaming, persistence, interruption handling | Chat panel, streaming, stop | Done |
| 6 Citations | Persisted verifiable citations | Chips, quote banner, PDF page + text highlight | Done |
| 7 Quality | RAG eval, security hardening, injection quarantine | Playwright e2e, dark mode, responsive | Done (see `specs/testing/strategy.md`) |

Not done / deferred by design: OCR, Redis (not needed), shadcn CLI components (UI primitives are hand-written in `components/ui`), multi-process rate limiting.
