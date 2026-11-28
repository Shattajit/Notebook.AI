# Security design (as implemented)

**Authentication**: argon2 password hashes; random session token, only its SHA-256 stored; HttpOnly + SameSite=Lax cookie (`Secure` via `COOKIE_SECURE`); sessions expire and are revoked server-side on logout; login does equal work for unknown emails and returns one generic message; auth endpoints rate limited (per client IP; `TRUST_FORWARDED_FOR` only behind a trusted proxy).

**CSRF**: signed double-submit. Token = HMAC(session secret, session token); verified inside the `current_user` dependency for every non-GET request, so it cannot be forgotten per route.

**Authorization**: every resource is reached through its notebook and `user_id`; other users' resources return 404. Covered by tests for notebooks, sources (including file download), conversations and retrieval.

**Files**: size cap while streaming the upload, extension allow-list, signature check (`%PDF-`, ZIP + `word/document.xml`, UTF-8 text without NUL), decompressed-size check for DOCX, sanitized display name, server-generated storage keys, path-traversal guard, PDFs served with `nosniff` and CSP `sandbox`, nothing is ever executed. Page-count limit for PDFs.

**AI**: retrieved text is untrusted. Defenses: delimiter neutralization, quarantine of instruction-like sentences before prompting, system prompt + trailing grounding reminder, retrieval filtered by notebook and COMPLETED status, no secrets in prompts, fixed refusal text (no model call) when evidence is weak, citations only to persisted chunks (invalid `[n]` removed).

**Secrets/config**: never in the repo; env or a JSON file outside it (`SECRETS_FILE`); fail fast when missing; never logged. Logs are JSON with request IDs and no passwords, tokens or document text.

**Residual risks**: in-memory rate limiter (per process); regex quarantine can miss novel attacks or hide a benign sentence that looks like an instruction (the viewer still shows the original); no virus scanning of uploads; session cookie must be served over HTTPS in production.
