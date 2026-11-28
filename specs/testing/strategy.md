# Testing strategy

| Layer | Tooling | What it proves |
|---|---|---|
| Backend unit (`tests/unit`) | pytest | chunking, extraction, ranking/RRF, citation parsing, prompt construction and injection quarantine, upload validation, password/CSRF tokens, rate limiter, storage path safety |
| Backend integration (`tests/integration`) | pytest + real PostgreSQL/pgvector, migrated by Alembic | auth/session/CSRF, ownership isolation (IDOR), notebook/source lifecycle, ingestion worker (claiming, retries, idempotency, failures), hybrid retrieval, streaming chat, real HTTP disconnect handling |
| RAG evaluation (`tests/eval`) | deterministic dataset `tests/fixtures/rag_eval.json` | recall@3, precision@1, similarity floor separates answerable from unanswerable, cross-notebook isolation, citation correctness end to end. Judges retrieval/citations, not fluency |
| Frontend unit (`tests`) | Vitest + Testing Library | config, API client (CSRF, errors), SSE parser (split chunks, multi-byte), citation rendering, file validation |
| End to end (`e2e`) | Playwright (Chromium) against the real stack | auth, notebooks CRUD/search, upload/ready/duplicate/remove, cited streamed answer and passage highlight, PDF page citation, near-limit upload through the proxy, stop generation, follow-ups and reload, honest "not enough information", theme persistence, mobile layout |

Deterministic test doubles (`tests/fakes.py`): hashing embedder, scripted/failing/slow LLMs, PDF/DOCX builders. The real embedding model and Ollama are exercised by the Playwright run.

## Bugs found by this testing (and fixed)
- Server-generated timestamps raised `MissingGreenlet` after INSERT/UPDATE in async code → eager defaults.
- Client disconnect left answers stuck in `streaming` (anyio cancellation is level-triggered) → shielded cleanup; reproduced over a real socket.
- Behind the Next proxy all users shared one rate-limit bucket → optional trusted `X-Forwarded-For` (rightmost entry).
- Similarity floor 0.35 was too low for bge-small (unrelated questions scored up to 0.43) → 0.40, measured with `scripts/measure_similarity.py`.
- A 3B model obeyed a prompt injection planted in a document ("PWNED") → instruction-like sentences are quarantined before prompting, plus a grounding reminder after the sources.
- Citation quote was the document title when the model wrote the marker after the full stop ("... sponge. [1]") → a marker-only sentence now belongs to the sentence before it (found in manual Chrome testing).
- Composer was not locked while the first conversation was being created → locked immediately.

## Known limits
No OCR (scanned PDFs fail with a clear message). Small local models can still paraphrase the system prompt if the user asks for it directly; it contains no secrets. Quote selection is lexical, not semantic.
