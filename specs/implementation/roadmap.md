# Implementation Roadmap

Backend and frontend are separate projects (`backend/`, `frontend/`) built in lockstep, phase by phase. Each phase ends with passing tests and your approval. Phases follow `PROJECT_SPECIFICATION.md` section 20.

| Phase | Backend | Frontend | Status |
|---|---|---|---|
| 1 Foundation | FastAPI app factory, typed config + secrets loading, JSON logging, correlation IDs, error format, health endpoints, Alembic + pgvector migration, Dockerfile, pytest | Next.js app, env config, central API client, health status page, Vitest | Done and verified (Compose, pgvector migration, readiness against real Postgres) |
| 2 Auth + Notebooks | Identity, sessions, notebook CRUD, ownership | Auth screens, dashboard | Next |
| 3 Documents | Upload, validation, storage, status | Sources panel, upload progress | |
| 4 Ingestion | Extraction, chunking, embeddings, worker | Processing indicators | |
| 5 Retrieval + Chat | Hybrid search, LLM, SSE | Chat panel, streaming | |
| 6 Citations | Citation persistence | Citation navigation, preview | |
| 7 Quality | RAG eval, security review | Playwright E2E, polish | |

Deferred by design: Playwright (Phase 2+, when there are flows to test), TanStack Query / Zod / React Hook Form / shadcn (added when first used), Redis (not needed for MVP).
