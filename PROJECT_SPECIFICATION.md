# PROJECT SPECIFICATION
# AI NOTEBOOK — AI-Powered Research & Knowledge Workspace

**Document Type:** Master Product & Engineering Specification  
**Specification Version:** 1.0  
**Project Status:** Proposed  
**Development Methodology:** Specification-Driven Development (SDD)  
**Architecture:** Modular Monolith + Clean Architecture  
**Primary Objective:** Build a zero-cost-first, AI-powered notebook application inspired by Google NotebookLM.

---

# 1. PROJECT VISION

Build a premium AI-powered research and knowledge management application that enables users to collect, organize, understand, search, and interact with their own documents through artificial intelligence.

The application will allow users to create notebooks, upload research materials, ask questions about their sources, receive contextually relevant answers, and navigate directly to the original information through citations.

The application should provide an experience comparable in quality and usability to modern commercial AI research products.

However, the implementation must remain independent, open-source-friendly, and zero-cost-first.

## 1.1 Product Philosophy

The product must follow these principles:

1. Source-grounded intelligence: AI answers should be based on the user's actual sources.
2. Transparency: Every factual answer should expose its supporting references.
3. User ownership: Users control their notebooks and uploaded documents.
4. Privacy: Documents belonging to one user must never leak into another user's context.
5. Simplicity: Complex AI functionality should be presented through an intuitive interface.
6. Extensibility: New AI capabilities must be addable without rewriting existing modules.
7. Cost efficiency: The application must operate locally without mandatory paid AI services.
8. Engineering quality: Maintainable architecture takes precedence over shortcuts.

---

# 2. PRODUCT SCOPE

## 2.1 Core Product Features

The initial product must support:

### A. Authentication
- User registration.
- User login.
- User logout.
- Secure password storage.
- Session management.
- Authenticated access to notebooks.

### B. Notebook Management
- Create notebooks.
- Rename notebooks.
- Delete notebooks.
- View all notebooks.
- Open a specific notebook.
- Display notebook metadata.
- Maintain independent source collections per notebook.

### C. Source Management
- Upload documents.
- View uploaded sources.
- Remove sources.
- View processing status.
- View document metadata.
- Preview supported documents.
- Handle processing failures.

Supported formats in MVP:
- PDF.
- DOCX.
- TXT.
- Markdown.

### D. AI Chat
- Ask questions about notebook sources.
- Receive AI-generated answers.
- Stream answers progressively.
- Maintain conversation history.
- Start new conversations.
- Continue previous conversations.
- Display source citations.
- Open cited document locations.
- Clearly communicate insufficient source information.

### E. RAG Engine
- Document extraction.
- Text normalization.
- Document-aware chunking.
- Local embedding generation.
- Vector storage.
- Hybrid retrieval.
- Context construction.
- LLM generation.
- Citation resolution.

### F. User Experience
- Responsive notebook interface.
- Dark mode.
- Light mode.
- Loading states.
- Error states.
- Empty states.
- Processing indicators.
- Toast notifications.
- Keyboard accessibility.

---

# 3. OUT OF SCOPE FOR MVP

The following features must not be implemented during the initial MVP unless explicitly approved:

- Audio overviews.
- AI-generated podcasts.
- Video generation.
- AI-generated presentations.
- Real-time multi-user collaboration.
- Public notebook sharing.
- Team workspaces.
- Subscription management.
- Paid AI provider integration.
- Mobile native applications.
- Complex agentic tool execution.
- Autonomous web browsing.

The architecture should not prevent these features from being introduced later.

Do not implement speculative functionality.

---

# 4. MANDATORY TECHNOLOGY STACK

The following technology stack is approved.

Changing these technologies requires explicit approval.

## 4.1 Frontend

| Technology | Responsibility |
|---|---|
| Next.js | Frontend framework |
| React | UI rendering |
| TypeScript | Static typing |
| Tailwind CSS | Styling |
| shadcn/ui | UI components |
| Lucide | Icons |
| TanStack Query | Server-state management |
| React Hook Form | Form management |
| Zod | Validation |
| Playwright | E2E testing |

Requirements:
- Use Next.js App Router.
- Enable TypeScript strict mode.
- Prefer React Server Components.
- Use Client Components only when necessary.
- Avoid unnecessary global state.
- Keep API communication centralized.
- Use reusable design-system components.

## 4.2 Backend

| Technology | Responsibility |
|---|---|
| Python | Programming language |
| FastAPI | HTTP API |
| Pydantic v2 | Validation and DTOs |
| SQLAlchemy 2.0 | ORM |
| Alembic | Database migrations |
| Pytest | Testing |
| Ruff | Linting and formatting |

Requirements:
- Use asynchronous endpoints where beneficial.
- Use dependency injection.
- Keep route handlers thin.
- Separate domain logic from infrastructure.
- Centralize exception handling.
- Use typed interfaces and explicit dependencies.

## 4.3 Database

PostgreSQL is the primary database.

Use pgvector for vector storage and similarity search.

Use PostgreSQL Full-Text Search for keyword retrieval.

Do not introduce another database without approval.

## 4.4 AI Infrastructure

Use:
- Ollama for local LLM inference.
- Sentence Transformers for local embedding generation.
- Hugging Face-compatible models where appropriate.

Model selection must consider:
- Available RAM.
- GPU and VRAM availability.
- Inference speed.
- Model quality.
- Model license.
- Context window.
- Embedding dimensions.

The embedding model must remain configurable.

The selected embedding model and its dimensions must remain consistent with the database vector schema.

A model change requiring different embedding dimensions must use an explicit migration and re-indexing process.

No mandatory API keys or paid inference services are allowed.

---

# 5. SYSTEM ARCHITECTURE

## 5.1 Architectural Style

Use a Modular Monolith with Clean Architecture inside each business module.

The backend must initially run as two application processes:

1. API process.
2. Background worker process.

Both processes share the same application code and business modules.

They must not duplicate business logic.

Do not implement microservices for the MVP.

## 5.2 Backend Architectural Layers

Each business module must follow:

**Domain Layer**
- Entities.
- Value objects.
- Domain services.
- Business rules.
- Domain exceptions.
- Repository abstractions.

**Application Layer**
- Use cases.
- Application services.
- DTOs.
- Interfaces.
- Transaction orchestration.

**Infrastructure Layer**
- SQLAlchemy implementations.
- Repository implementations.
- AI provider adapters.
- File storage adapters.
- External library integrations.

**Presentation Layer**
- FastAPI routers.
- Request and response schemas.
- Authentication dependencies.
- HTTP-specific error mapping.

Dependency direction must point inward.

The domain must never import FastAPI, SQLAlchemy, Ollama, or infrastructure-specific libraries.

## 5.3 Backend Modules

The application must contain these logical modules:

### Identity
Responsible for:
- User registration.
- Login.
- Logout.
- Password management.
- Session management.
- Authentication.

### Notebooks
Responsible for:
- Notebook creation.
- Notebook modification.
- Notebook deletion.
- Notebook ownership.
- Notebook retrieval.

### Sources
Responsible for:
- Document uploads.
- Document metadata.
- Document deletion.
- Document listing.
- Document processing status.

### Ingestion
Responsible for:
- Document extraction.
- Text normalization.
- Chunking.
- Metadata enrichment.
- Embedding generation orchestration.
- Processing lifecycle.

### Knowledge
Responsible for:
- Embedding provider abstraction.
- Vector storage.
- Keyword search.
- Hybrid retrieval.
- Reranking abstraction.
- Context assembly.

### Conversations
Responsible for:
- Conversation creation.
- Message persistence.
- Chat history.
- Question-answer orchestration.
- LLM provider abstraction.
- Citation association.

Modules must communicate through application-level interfaces or explicitly defined contracts.

Avoid direct access to another module's internal repositories or ORM models.

---

# 6. PROJECT STRUCTURE

## 6.1 Backend

```text
backend/
├── src/
│   └── app/
│       ├── modules/
│       │   ├── identity/
│       │   │   ├── domain/
│       │   │   ├── application/
│       │   │   ├── infrastructure/
│       │   │   └── presentation/
│       │   │
│       │   ├── notebooks/
│       │   ├── sources/
│       │   ├── ingestion/
│       │   ├── knowledge/
│       │   └── conversations/
│       │
│       ├── shared/
│       │   ├── domain/
│       │   ├── infrastructure/
│       │   └── kernel/
│       │
│       ├── api/
│       │   ├── v1/
│       │   └── middleware/
│       │
│       ├── bootstrap/
│       ├── worker/
│       ├── core/
│       └── main.py
│
├── migrations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   └── fixtures/
│
├── pyproject.toml
├── Dockerfile
└── README.md
```

## 6.2 Frontend

```text
frontend/
├── src/
│   ├── app/
│   │   ├── (auth)/
│   │   ├── (workspace)/
│   │   └── layout.tsx
│   │
│   ├── features/
│   │   ├── authentication/
│   │   ├── notebooks/
│   │   ├── sources/
│   │   ├── document-viewer/
│   │   ├── conversations/
│   │   └── citations/
│   │
│   ├── components/
│   │   ├── ui/
│   │   ├── layout/
│   │   └── shared/
│   │
│   ├── hooks/
│   ├── lib/
│   │   ├── api/
│   │   ├── auth/
│   │   └── utils/
│   │
│   ├── types/
│   └── config/
│
├── public/
├── tests/
├── package.json
└── README.md
```

Do not blindly create every directory before its implementation is needed.

---

# 7. DATABASE SPECIFICATION

Use UUID primary keys.

All user-owned resources must have explicit ownership relationships.

## 7.1 Entities

### User
- id
- email
- password_hash
- display_name
- created_at
- updated_at

### UserSession
- id
- user_id
- token_hash
- expires_at
- created_at
- last_used_at

### Notebook
- id
- user_id
- title
- description
- created_at
- updated_at

### Document
- id
- notebook_id
- filename
- original_filename
- mime_type
- file_size
- storage_key
- checksum
- processing_status
- processing_error
- created_at
- updated_at

### DocumentChunk
- id
- document_id
- notebook_id
- chunk_index
- content
- page_number
- section_title
- token_count
- embedding
- metadata
- created_at

### Conversation
- id
- notebook_id
- user_id
- title
- created_at
- updated_at

### Message
- id
- conversation_id
- role
- content
- status
- created_at

### Citation
- id
- message_id
- document_id
- chunk_id
- page_number
- quoted_text
- source_position
- created_at

These are logical entities. The final relational schema, indexes, constraints, deletion behavior, and ORM mappings must be defined in the database specification before implementation.

## 7.2 Database Rules

- Use foreign keys.
- Use appropriate indexes.
- Use database constraints.
- Use Alembic migrations.
- Avoid N+1 queries.
- Use transactions where required.
- Never trust frontend ownership identifiers.
- Enforce notebook ownership on every relevant backend operation.
- Delete dependent data consistently.
- Do not expose embeddings through ordinary API responses.

---

# 8. DOCUMENT INGESTION SPECIFICATION

## 8.1 Supported Documents

MVP:
- PDF.
- DOCX.
- TXT.
- Markdown.

## 8.2 Processing Lifecycle

A document must move through explicit states:

```text
UPLOADED
   |
   v
QUEUED
   |
   v
PROCESSING
   |
   +------> FAILED
   |
   v
COMPLETED
```

Only completed documents can participate in retrieval.

Failed documents must expose a useful error status without exposing sensitive internal exception information.

## 8.3 Processing Pipeline

```text
Upload
  |
  v
Validate File
  |
  v
Store Original
  |
  v
Create Processing Job
  |
  v
Extract Text
  |
  v
Normalize Content
  |
  v
Split into Chunks
  |
  v
Generate Embeddings
  |
  v
Persist Chunks
  |
  v
Mark Completed
```

## 8.4 Chunking Requirements

Implement a configurable chunking strategy.

Consider:
- Token-based chunk sizing.
- Chunk overlap.
- Paragraph boundaries.
- Heading boundaries.
- Page boundaries.
- Document structure.

Each chunk must preserve sufficient source metadata to support citation resolution.

Do not hardcode chunking parameters throughout the application.

The chunking strategy must be independently testable.

## 8.5 Processing Reliability

- Jobs must be persistent.
- Jobs must support retries.
- Jobs must be idempotent.
- Duplicate processing must be prevented.
- Processing failures must be recorded.
- Job status must be visible through the API.
- Partially written ingestion data must not be exposed as completed data.
- Reprocessing must not create duplicate active chunks.

The job queue implementation must be selected during architecture planning and must satisfy the zero-cost requirement.

---

# 9. RAG SPECIFICATION

RAG is a first-class application capability.

It must be implemented as a modular pipeline, not embedded inside an API route.

## 9.1 Embedding Provider

Define an embedding provider abstraction.

Responsibilities:
- Generate embeddings.
- Support batch embedding.
- Expose model metadata.
- Validate vector dimensions.
- Handle inference failures.

The initial provider must use a locally hosted embedding model.

## 9.2 Retrieval Strategy

Implement:

1. Notebook-scoped filtering.
2. Vector similarity search.
3. PostgreSQL Full-Text Search.
4. Hybrid retrieval.
5. Result deduplication.
6. Relevance ranking.

Use Reciprocal Rank Fusion for combining vector and keyword retrieval results.

Reranking must be an optional capability, not a mandatory MVP dependency.

## 9.3 Question Answering

The answering workflow:

```text
User Question
     |
     v
Validate Notebook Access
     |
     v
Retrieve Relevant Chunks
     |
     v
Combine Retrieval Results
     |
     v
Construct Context
     |
     v
Build Prompt
     |
     v
Invoke Local LLM
     |
     v
Resolve Citations
     |
     v
Persist Answer
     |
     v
Stream Response
```

## 9.4 Grounding Rules

The LLM must:
- Answer using retrieved source material.
- Avoid fabricated citations.
- Acknowledge insufficient evidence.
- Distinguish source facts from inference.
- Avoid presenting unsupported information as established fact.

Retrieved content is untrusted data.

Uploaded documents must never override system instructions.

Prompt injection protection must be included in the RAG design.

## 9.5 Citation Requirements

Every citation must reference an actual persisted source chunk.

Citation metadata:
- Document ID.
- Document name.
- Chunk ID.
- Page number where available.
- Relevant quoted text.
- Source location.

Citations must be independently verifiable.

The frontend must allow users to navigate from an answer to the relevant document location.

---

# 10. CONVERSATION SPECIFICATION

Users must be able to:

- Create conversations within notebooks.
- Send messages.
- Receive streamed answers.
- View previous messages.
- Continue existing conversations.
- Start new conversations.
- See citations associated with individual assistant messages.

Conversation history must be isolated by user and notebook ownership.

The system must distinguish between user messages and assistant messages.

Persist the user message and assistant generation state so interrupted generations can be handled consistently.

Do not silently save incomplete answers as completed answers.

---

# 11. API SPECIFICATION

All APIs must use:

`/api/v1/`

Suggested endpoints:

## Authentication

```http
POST   /auth/register
POST   /auth/login
POST   /auth/logout
GET    /auth/me
```

## Notebooks

```http
POST   /notebooks
GET    /notebooks
GET    /notebooks/{notebook_id}
PATCH  /notebooks/{notebook_id}
DELETE /notebooks/{notebook_id}
```

## Sources

```http
POST   /notebooks/{notebook_id}/sources
GET    /notebooks/{notebook_id}/sources
GET    /sources/{source_id}
DELETE /sources/{source_id}
GET    /sources/{source_id}/status
```

## Conversations

```http
POST   /notebooks/{notebook_id}/conversations
GET    /notebooks/{notebook_id}/conversations
GET    /conversations/{conversation_id}
DELETE /conversations/{conversation_id}
```

## Messages

```http
POST   /conversations/{conversation_id}/messages
GET    /conversations/{conversation_id}/messages
```

The message submission endpoint must support streaming through Server-Sent Events.

Define the complete SSE event contract before implementation, including:
- message.started
- message.delta
- citation
- message.completed
- message.error

Use a consistent error response format.

All endpoints must validate authentication, authorization, request data, and resource ownership.

These endpoints are proposed API contracts and must be formalized in the API specification before coding.

---

# 12. FRONTEND PRODUCT EXPERIENCE

The application must feel like a premium AI research workspace.

It must not look like a generic admin dashboard.

## 12.1 Design Direction

Visual characteristics:
- Minimalist.
- Premium.
- Elegant.
- Modern.
- Excellent typography.
- Consistent spacing.
- Carefully designed interactions.
- Subtle animation.
- Responsive layout.
- Dark and light themes.

Avoid excessive gradients, excessive glassmorphism, and unnecessary decoration.

## 12.2 Main Screens

### Landing / Authentication
- Clean login interface.
- Registration interface.
- Useful validation messages.

### Workspace Dashboard
- Notebook overview.
- Recent notebooks.
- Create notebook action.
- Search notebooks.
- Empty state for new users.

### Notebook Workspace

The primary notebook interface should contain:

**Sources Panel**
- Upload sources.
- View uploaded documents.
- Processing indicators.
- Remove sources.
- Select and inspect sources.

**Main Content Area**
- Notebook overview.
- Source previews.
- Research content.
- Document navigation.

**AI Chat Panel**
- Conversation interface.
- Suggested questions.
- Streaming answers.
- Citations.
- Conversation history.

Do not force a rigid three-column design on smaller devices.

## 12.3 UI Quality Requirements

Every visible control must have a meaningful action.

Implement:
- Skeleton loading.
- Empty states.
- Error states.
- Disabled states.
- Confirmation dialogs.
- Upload progress.
- Processing progress.
- Responsive navigation.
- Accessible keyboard interactions.

No placeholder buttons must be presented as completed features.

---

# 13. SECURITY SPECIFICATION

Security requirements apply to every layer.

## Authentication
- Secure password hashing.
- HttpOnly cookies.
- Secure cookie configuration.
- CSRF protection appropriate to the authentication strategy.
- Session expiration.
- Session revocation.
- Rate limiting for authentication endpoints.

## Authorization
- Enforce resource ownership on the backend.
- Never rely on frontend authorization.
- Prevent insecure direct object reference vulnerabilities.
- Restrict retrieval to authorized notebook sources.

## File Security
- File size limits.
- File type validation.
- File signature checks.
- Safe filenames.
- Path traversal prevention.
- Safe storage keys.
- No execution of uploaded files.
- Consider archive bombs and malformed document inputs.

## AI Security
- Treat uploaded documents as untrusted.
- Defend against prompt injection.
- Do not execute instructions extracted from documents.
- Do not expose secrets to LLM prompts.
- Prevent cross-user and cross-notebook retrieval leakage.

## General Security
- Environment-based secrets.
- No credentials in source control.
- Parameterized database access.
- Centralized exception handling.
- Security-focused tests.
- Structured logs without sensitive content.

---

# 14. BACKGROUND WORKER SPECIFICATION

Document processing must not run synchronously inside the upload request.

Use a separate worker process.

The worker must:
- Retrieve pending jobs.
- Claim jobs safely.
- Process documents.
- Update processing status.
- Handle retries.
- Record failures.
- Prevent duplicate processing.

The API must remain responsive while documents are being processed.

Use persistent job state and safe concurrency controls.

Do not introduce additional infrastructure without demonstrating its necessity.

---

# 15. TESTING SPECIFICATION

## Backend Tests

Unit tests:
- Domain rules.
- Application use cases.
- Chunking logic.
- Retrieval ranking.
- Citation resolution.
- Authorization rules.

Integration tests:
- PostgreSQL repositories.
- pgvector retrieval.
- Job persistence.
- Document ingestion.
- LLM provider adapters.

API tests:
- Authentication.
- Notebook CRUD.
- Source uploads.
- Conversation creation.
- Message streaming.
- Ownership validation.

## RAG Evaluation

Maintain a small, deterministic evaluation dataset.

Evaluate:
- Retrieval relevance.
- Retrieval precision.
- Citation correctness.
- Grounded answer quality.
- Insufficient-context behavior.
- Cross-notebook isolation.

Do not rely exclusively on whether the LLM produces a fluent answer.

## Frontend Tests

- Component tests.
- Form validation.
- Notebook interactions.
- Upload states.
- Chat streaming.
- Citation navigation.
- Authentication flows.

## E2E Tests

Use Playwright for critical end-to-end user journeys.

A test must verify actual application behavior, not merely that a page loads.

---

# 16. OBSERVABILITY AND ERROR HANDLING

Implement:
- Structured logging.
- Request correlation IDs.
- Processing job identifiers.
- Consistent application errors.
- Meaningful error messages.
- Processing failure visibility.
- AI inference failure handling.

Never expose stack traces or sensitive internal information to users.

Logs must not contain passwords, session tokens, or unnecessary document content.

---

# 17. ZERO-COST REQUIREMENT

The application must be fully usable in local development without paid external services.

Mandatory:
- Local PostgreSQL.
- Local file storage.
- Local embedding generation.
- Local LLM inference.
- Open-source dependencies.
- Docker Compose.

No mandatory:
- OpenAI API.
- Gemini API.
- Anthropic API.
- Paid embeddings.
- Paid vector database.
- Paid background processing service.
- Paid storage service.

Model licensing must be checked.

Free hosted tiers must not be treated as unlimited or guaranteed infrastructure.

If hardware limitations prevent acceptable local inference, clearly explain the trade-offs.

Do not silently replace local inference with a paid API.

---

# 18. DEVELOPMENT AND DEPLOYMENT

The application must support local development through Docker Compose.

The development environment must include:
- Frontend.
- Backend API.
- Background worker.
- PostgreSQL with pgvector.
- Ollama integration.
- Persistent document storage.

Provide:
- Dockerfiles.
- Docker Compose configuration.
- Environment examples.
- Database migrations.
- Setup documentation.
- Test commands.
- Troubleshooting documentation.

Do not include actual secrets in environment examples.

Local inference must support running Ollama either inside or outside Docker, depending on hardware and operating-system configuration.

---

# 19. SPECIFICATION-DRIVEN DEVELOPMENT WORKFLOW

This project MUST follow SDD.

Specifications are the source of truth.

Required documentation:

```text
specs/
├── constitution.md
├── product/
│   ├── requirements.md
│   └── user-stories.md
│
├── architecture/
│   ├── system-architecture.md
│   ├── backend-architecture.md
│   ├── frontend-architecture.md
│   └── decisions/
│
├── database/
│   ├── schema.md
│   └── relationships.md
│
├── api/
│   └── contracts.md
│
├── features/
│   ├── authentication.md
│   ├── notebooks.md
│   ├── sources.md
│   ├── ingestion.md
│   ├── rag.md
│   ├── conversations.md
│   └── citations.md
│
├── ui/
│   ├── design-system.md
│   └── user-flows.md
│
├── testing/
│   └── strategy.md
│
└── implementation/
    └── roadmap.md
```

## Required workflow

For every feature:

1. Write the specification.
2. Define acceptance criteria.
3. Identify affected modules.
4. Define database changes.
5. Define API contracts.
6. Define frontend behavior.
7. Identify security considerations.
8. Define test cases.
9. Obtain approval.
10. Implement.
11. Run tests.
12. Verify acceptance criteria.
13. Update documentation.

Do not implement a feature based only on a vague conversational instruction.

If the requirements change, update the specification first.

Maintain traceability between requirements, implementation, and tests.

---

# 20. IMPLEMENTATION PHASES

## Phase 0 — Architecture and Specifications

Deliverables:
- Approved project constitution.
- Product requirements.
- Architecture documentation.
- Database design.
- API contracts.
- UI/UX design specification.
- RAG design.
- Security design.
- Implementation roadmap.

No application implementation.

## Phase 1 — Foundation

Deliverables:
- Repository structure.
- Docker Compose.
- PostgreSQL.
- FastAPI application.
- Next.js application.
- Configuration management.
- Database migrations.
- Logging.
- Health checks.
- Testing infrastructure.

## Phase 2 — Authentication and Notebooks

Deliverables:
- Registration.
- Login.
- Logout.
- Session management.
- Notebook CRUD.
- Workspace dashboard.

## Phase 3 — Document Management

Deliverables:
- Upload.
- Validation.
- File storage.
- Document metadata.
- Processing status.
- Document listing and deletion.

## Phase 4 — RAG Ingestion

Deliverables:
- Text extraction.
- Chunking.
- Local embeddings.
- pgvector persistence.
- Background worker.
- Retry and failure handling.

## Phase 5 — Retrieval and AI Chat

Deliverables:
- Vector search.
- Keyword search.
- Hybrid retrieval.
- Context construction.
- Local LLM integration.
- Streaming responses.
- Conversation persistence.

## Phase 6 — Citation Experience

Deliverables:
- Citation generation.
- Citation persistence.
- Source navigation.
- Document preview.
- Page-level references.

## Phase 7 — Quality and Polish

Deliverables:
- Comprehensive tests.
- RAG evaluation.
- Security review.
- UI polish.
- Performance improvements.
- Documentation.
- Final acceptance verification.

Do not begin the next phase until the previous phase has passed its acceptance criteria and received approval.

---

# 21. DEFINITION OF DONE

A feature is complete only if:

- The specification is approved.
- Acceptance criteria are satisfied.
- Architecture rules are respected.
- Input validation exists.
- Authorization is implemented.
- Error handling is implemented.
- Tests are written and passing.
- UI interactions work.
- Documentation is updated.
- No critical TODOs remain.
- No fake functionality is presented as complete.

A successful HTTP response does not automatically mean a feature is complete.

A visually attractive screen does not automatically mean a feature is complete.

---

# 22. STRICT AI CODING AGENT INSTRUCTIONS

You must follow this specification exactly.

You are NOT authorized to independently redefine the product.

You MUST NOT:

- Change the approved technology stack.
- Introduce paid services.
- Change architectural style.
- Introduce microservices.
- Skip specification creation.
- Implement unapproved features.
- Silently change API contracts.
- Silently change database models.
- Add unnecessary dependencies.
- Generate fake functionality.
- Claim tests passed without executing them.
- Modify unrelated modules.
- Skip security requirements.
- Replace local LLM inference with paid APIs.

When a technical decision is necessary:

1. Explain the problem.
2. Present the available approaches.
3. Explain trade-offs.
4. Identify cost implications.
5. Recommend one approach.
6. Wait for approval when it changes an approved requirement or architectural decision.

If a requirement is ambiguous, ask a focused question.

If a requirement is technically infeasible, explain why.

Never invent a requirement to justify an implementation.

---

# 23. FIRST EXECUTION INSTRUCTION

When this specification is provided to the AI coding agent:

DO NOT WRITE APPLICATION CODE.

DO NOT INITIALIZE THE PROJECT.

DO NOT INSTALL DEPENDENCIES.

DO NOT GENERATE FRONTEND COMPONENTS.

DO NOT CREATE DATABASE TABLES.

Your first responsibility is to review this specification.

Produce:

1. A complete understanding of the product.
2. Missing requirements.
3. Architectural conflicts.
4. Recommended technical decisions requiring approval.
5. Detailed MVP breakdown.
6. Database relationship proposal.
7. API contract proposal.
8. RAG design.
9. UI/UX direction.
10. Security threat assessment.
11. Testing strategy.
12. Phased implementation roadmap.

Identify assumptions explicitly.

Do not treat your recommendations as approved requirements.

Wait for explicit approval before proceeding.

**FINAL PRINCIPLE: THE SPECIFICATION IS THE SOURCE OF TRUTH. IMPLEMENTATION MUST FOLLOW THE SPECIFICATION, NOT THE OTHER WAY AROUND.**
