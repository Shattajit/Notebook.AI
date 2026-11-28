# API contracts (as implemented)

Base path `/api/v1`. JSON everywhere except uploads (multipart) and the answer stream (SSE). Authentication is an HttpOnly session cookie (`nb_session`); every non-GET request also needs the header `X-CSRF-Token` equal to the readable `nb_csrf` cookie.

## Errors
Every error: `{"error": {"code", "message", "request_id", "details?"}}`; `request_id` equals the `X-Request-ID` response header. Codes include `unauthorized`, `session_invalid`, `csrf_failed`, `not_found`, `conflict`, `duplicate_source`, `validation_error` (422, `details` = `[{field, message}]`), `weak_password`, `payload_too_large` (413), `unsupported_media_type` (415), `rate_limited` (429 + `Retry-After`), `invalid_state`, `not_ready`, `generation_in_progress` (409), `message_too_long`, `internal_error`. Other users' resources always return `not_found`.

## Endpoints
| Method & path | Notes |
|---|---|
| `GET /health/live`, `GET /health/ready` | ready = 503 when the database is down |
| `POST /auth/register` (201) · `POST /auth/login` · `POST /auth/logout` (204) · `GET /auth/me` | register/login set cookies and are rate limited |
| `POST /notebooks` · `GET /notebooks?q=` · `GET/PATCH/DELETE /notebooks/{id}` | list is newest-updated first; `source_count` included |
| `POST /notebooks/{id}/sources` (multipart `file`, 201) · `GET /notebooks/{id}/sources` | validated by size, extension, file signature, zip-bomb check; duplicate content → 409 |
| `GET /sources/{id}` · `GET /sources/{id}/status` · `DELETE /sources/{id}` | status values `UPLOADED→QUEUED→PROCESSING→COMPLETED \| FAILED` |
| `POST /sources/{id}/retry` | **addition to the proposed list**: re-queue a FAILED source |
| `GET /sources/{id}/preview` | **addition**: extracted chunks (text viewer / citation highlight); 409 until COMPLETED |
| `GET /sources/{id}/file` | **addition**: original file; PDFs inline, others as attachment; `nosniff` + CSP sandbox |
| `POST/GET /notebooks/{id}/conversations` · `GET/DELETE /conversations/{id}` | |
| `GET /conversations/{id}/messages` | each message includes its `citations` |
| `POST /conversations/{id}/messages` | body `{content}`; responds `text/event-stream` |

## SSE events (POST messages)
Validation/ownership errors are normal HTTP errors returned **before** streaming starts.
1. `message.started` `{message_id, user_message_id}`
2. `message.delta` `{text}` (repeated)
3. `citation` `{id, label, document_id, document_name, chunk_id, page_number, quoted_text, source_position}` (after the last delta)
4. `message.completed` `{message_id, content, citations[]}` — `content` is final (invalid `[n]` markers removed)
5. `message.error` `{code, message}` — the stored message is `failed`, never `completed`

If the client disconnects mid-stream the message is stored as `failed` ("interrupted"). On API start any leftover `streaming` messages are failed. One generation at a time per conversation.

## Behaviour contracts
- Only `COMPLETED` documents are retrievable; all retrieval is filtered by `notebook_id`.
- When the best vector similarity is below `RETRIEVAL_MIN_SIMILARITY` the answer is the fixed "not enough information" text and the model is **not** called.
- Citations reference persisted chunks and carry a verbatim quote from them. Deleting a source removes its citations; re-processing keeps old answers (chunk link set to null).
