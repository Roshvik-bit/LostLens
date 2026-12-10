# LostLens — Stage 0: Product Foundation & Technical Architecture

**Official Product Name:** LostLens  
**Tagline:** *Lost less. Found faster.*  
**Target Environment:** College campuses (extensible to larger public environments)  
**Stage:** 0 — Product Foundation & Technical Architecture (Blueprint Only)

---

## 1. Existing Workspace Inspection

Inspection of `/Users/roshvik/LostLens` on `2026-12-10`:
- **Directory State:** Empty (`ls -la` shows only `.` and `..`). No existing source code, package manifests, or git history.
- **Available Local Tooling:**
  - `python3`: `Python 3.14.7`
  - `node`: `v26.8.2`
  - `npm`: `11.19.1`
  - `git`: `git version 2.54.0`
  - `docker`: Not installed (`docker not found`).
- **Implication for Local Development:** Because Docker is unavailable locally, local PostgreSQL + `pgvector` should be run either via a managed cloud database (e.g., Supabase Postgres) or a native macOS installation (e.g., Homebrew `postgresql` + `pgvector`), rather than assuming Docker Compose.

---

## 2. Recommended Technology Architecture

| Layer | Technology | Rationale & Trade-offs |
| :--- | :--- | :--- |
| **Frontend** | React + TypeScript + Tailwind CSS (Vite) | Fast iteration, strict type safety for complex report/match/verification payloads, and clean utility styling. |
| **Backend** | Python + FastAPI | Native async support, Pydantic v2 validation, automatic OpenAPI docs, and first-class ecosystem compatibility with LangGraph and Google GenAI SDK. |
| **AI & Agents** | Google Gemini API (`google-genai`) + LangGraph | Gemini provides unified multimodal image+text understanding and embeddings. LangGraph provides deterministic state-machine orchestration, observable node execution traces, and retry/failure handling. |
| **Database** | PostgreSQL + `pgvector` | Single transactional store for relational entities (users, reports, claims, audit logs) and vector similarity search (`ivfflat` / `hnsw` indexes) without syncing a separate vector DB. |
| **Object Storage** | Supabase Storage (or S3-compatible) | Signed URLs for secure image uploads/downloads, avoiding storing binary blobs in Postgres. |
| **Real-time** | FastAPI WebSockets (with DB-backed Notifications) | Lightweight push notifications for match alerts, claim updates, and handover approvals; backed by `Notifications` table for offline persistence. |

**Key Trade-off:** Using Supabase (Postgres + `pgvector` + Storage) reduces local infrastructure friction (especially without Docker), while keeping standard SQL/S3 interfaces so the app can migrate to any managed Postgres/S3 provider later.

---

## 3. Proposed Project Folder Structure

```text
LostLens/
├── README.md
├── docs/
│   └── STAGE_0_ARCHITECTURE.md
├── backend/
│   ├── pyproject.toml
│   ├── .env.example
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   └── app/
│       ├── main.py                  # FastAPI app, CORS, WebSocket mount
│       ├── core/
│       │   ├── config.py            # Settings & env validation
│       │   ├── security.py          # JWT, password hashing, RBAC
│       │   └── database.py          # Async SQLAlchemy + pgvector session
│       ├── models/                  # SQLAlchemy ORM models
│       ├── schemas/                 # Pydantic request/response schemas
│       ├── api/
│       │   ├── deps.py              # Auth & DB dependencies
│       │   └── v1/
│       │       ├── auth.py
│       │       ├── reports.py       # Lost & Found report endpoints
│       │       ├── matches.py       # Match investigation & ranking
│       │       ├── verification.py  # Private Q&A & claims
│       │       ├── recovery.py      # Handover & recovery tracking
│       │       ├── notifications.py # REST + WebSocket
│       │       └── admin.py         # Audit logs & oversight
│       ├── agents/
│       │   ├── state.py             # LangGraph TypedDict state
│       │   ├── graph.py             # Coordinator workflow graph
│       │   ├── vision_agent.py
│       │   ├── description_agent.py
│       │   ├── context_agent.py
│       │   ├── matching_agent.py
│       │   ├── verification_agent.py
│       │   └── recovery_agent.py
│       ├── services/
│       │   ├── gemini_service.py    # Multimodal & embedding client
│       │   ├── matching_engine.py   # Deterministic + vector scoring
│       │   └── storage_service.py   # Signed URLs & image validation
│       └── tests/
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── tailwind.config.ts
    └── src/
        ├── api/                     # Typed API client & WS hook
        ├── components/              # Reusable UI components
        ├── context/                 # Auth & notification context
        ├── pages/                   # 12 planned application pages
        └── types/                   # Shared TypeScript interfaces
```

---

## 4. Database Entity Relationship Design

### Core Entities

1. **`Users`**
   - `id` (UUID, PK), `email` (TEXT, UNIQUE, NOT NULL), `password_hash` (TEXT, NOT NULL), `full_name` (TEXT), `role` (ENUM: `student`, `staff`, `admin`), `campus_id` (TEXT), `created_at` (TIMESTAMPTZ).
2. **`LostReports`**
   - `id` (UUID, PK), `user_id` (UUID, FK -> `Users.id`), `title` (TEXT), `category` (TEXT), `color` (TEXT), `brand` (TEXT, nullable), `description` (TEXT), `last_seen_location` (TEXT), `last_seen_lat` (FLOAT, nullable), `last_seen_lng` (FLOAT, nullable), `last_seen_at` (TIMESTAMPTZ), `private_identifying_details` (TEXT — **never returned in public APIs**), `status` (ENUM: `open`, `matched`, `recovered`, `closed`), `created_at` (TIMESTAMPTZ).
3. **`FoundReports`**
   - `id` (UUID, PK), `finder_id` (UUID, FK -> `Users.id`), `title` (TEXT), `category` (TEXT), `color` (TEXT), `brand` (TEXT, nullable), `description` (TEXT), `found_location` (TEXT), `found_lat` (FLOAT, nullable), `found_lng` (FLOAT, nullable), `found_at` (TIMESTAMPTZ), `private_holding_details` (TEXT — **never returned in public APIs**), `status` (ENUM: `open`, `matched`, `claimed`, `recovered`), `created_at` (TIMESTAMPTZ).
4. **`ItemImages`**
   - `id` (UUID, PK), `report_type` (ENUM: `lost`, `found`), `report_id` (UUID, indexed), `storage_path` (TEXT), `mime_type` (TEXT), `is_primary` (BOOLEAN), `created_at` (TIMESTAMPTZ).
5. **`ItemCharacteristics`**
   - `id` (UUID, PK), `report_type` (ENUM: `lost`, `found`), `report_id` (UUID, UNIQUE per report), `ai_category` (TEXT), `ai_colors` (JSONB), `ai_brand` (TEXT, nullable), `visible_features` (JSONB), `semantic_summary` (TEXT), `text_embedding` (`vector(768)`), `image_embedding` (`vector(768)`), `created_at` (TIMESTAMPTZ).
6. **`MatchCandidates`**
   - `id` (UUID, PK), `lost_report_id` (UUID, FK -> `LostReports.id`), `found_report_id` (UUID, FK -> `FoundReports.id`), `image_similarity` (FLOAT), `text_similarity` (FLOAT), `category_score` (FLOAT), `color_score` (FLOAT), `location_score` (FLOAT), `temporal_score` (FLOAT), `feature_score` (FLOAT), `overall_rank_score` (FLOAT), `explanation` (TEXT), `status` (ENUM: `pending`, `notified`, `dismissed`, `verified`), `created_at` (TIMESTAMPTZ).
   - Unique constraint on `(lost_report_id, found_report_id)`.
7. **`VerificationQuestions`**
   - `id` (UUID, PK), `match_id` (UUID, FK -> `MatchCandidates.id`), `question_text` (TEXT), `expected_hint_source` (TEXT — internal reference only), `created_at` (TIMESTAMPTZ).
8. **`VerificationResponses`**
   - `id` (UUID, PK), `question_id` (UUID, FK -> `VerificationQuestions.id`), `claimant_id` (UUID, FK -> `Users.id`), `answer_text` (TEXT), `ai_assessment` (TEXT), `ai_consistency_flag` (ENUM: `consistent`, `partial`, `inconsistent`), `created_at` (TIMESTAMPTZ).
9. **`Claims`**
   - `id` (UUID, PK), `match_id` (UUID, FK -> `MatchCandidates.id`), `claimant_id` (UUID, FK -> `Users.id`), `status` (ENUM: `pending_verification`, `pending_human_approval`, `approved`, `rejected`), `reviewed_by` (UUID, FK -> `Users.id`, nullable), `review_notes` (TEXT, nullable), `created_at` (TIMESTAMPTZ), `updated_at` (TIMESTAMPTZ).
10. **`Notifications`**
    - `id` (UUID, PK), `user_id` (UUID, FK -> `Users.id`), `type` (TEXT), `title` (TEXT), `body` (TEXT), `related_entity_type` (TEXT), `related_entity_id` (UUID), `is_read` (BOOLEAN, default `false`), `created_at` (TIMESTAMPTZ).
11. **`RecoveryRecords`**
    - `id` (UUID, PK), `claim_id` (UUID, FK -> `Claims.id`, UNIQUE), `handover_location` (TEXT), `handover_at` (TIMESTAMPTZ), `approved_by` (UUID, FK -> `Users.id`), `notes` (TEXT).
12. **`AgentExecutions`**
    - `id` (UUID, PK), `workflow_run_id` (UUID, indexed), `agent_name` (TEXT), `trigger_report_type` (TEXT), `trigger_report_id` (UUID), `input_summary` (JSONB), `output_summary` (JSONB), `status` (ENUM: `started`, `completed`, `failed`), `error_message` (TEXT, nullable), `duration_ms` (INTEGER), `created_at` (TIMESTAMPTZ).

### Indexes & Vector Requirements
- `pgvector` extension enabled (`CREATE EXTENSION IF NOT EXISTS vector;`).
- HNSW indexes on `ItemCharacteristics.text_embedding` and `ItemCharacteristics.image_embedding` using cosine distance (`vector_cosine_ops`).
- B-tree indexes on `(report_type, report_id)`, `MatchCandidates(lost_report_id, overall_rank_score DESC)`, `Notifications(user_id, is_read)`, and `AgentExecutions(workflow_run_id)`.

---

## 5. API Endpoint Specification

All endpoints prefixed with `/api/v1`:

- **Auth (`/auth`)**
  - `POST /auth/register` — Create user account
  - `POST /auth/login` — Issue JWT access token
  - `GET /auth/me` — Current user profile
- **Reports (`/reports`)**
  - `POST /reports/lost` — Create lost-item report + trigger async investigation
  - `POST /reports/found` — Create found-item report + trigger async investigation
  - `GET /reports/lost` & `GET /reports/found` — Public/authenticated browse (excludes `private_identifying_details` and `private_holding_details`)
  - `GET /reports/{type}/{id}` — Report detail (private fields visible only to owner/admin)
  - `POST /reports/{type}/{id}/images/upload-url` — Generate signed upload URL
- **Matches (`/matches`)**
  - `GET /matches/report/{type}/{id}` — Ranked `MatchCandidates` with signal breakdown and explanation
  - `POST /matches/{match_id}/investigate` — Re-run or inspect LangGraph investigation trace
  - `POST /matches/{match_id}/dismiss` — Dismiss false positive
- **Verification & Claims (`/claims`)**
  - `POST /claims` — Initiate claim on a `MatchCandidate` (generates `VerificationQuestions`)
  - `GET /claims/{claim_id}/questions` — Fetch verification questions for claimant
  - `POST /claims/{claim_id}/answers` — Submit answers; `VerificationAgent` evaluates consistency
  - `POST /claims/{claim_id}/approve` — Human-only (`staff`/`admin` or verified finder) approval
  - `POST /claims/{claim_id}/reject` — Reject claim
- **Recovery (`/recovery`)**
  - `POST /recovery` — Record completed handover (`RecoveryRecords`) and update report statuses to `recovered`
  - `GET /recovery/{claim_id}` — View recovery record
- **Notifications (`/notifications`)**
  - `GET /notifications` — List user notifications
  - `PATCH /notifications/{id}/read` — Mark as read
  - `WS /ws/notifications` — Authenticated WebSocket stream for real-time alerts
- **Admin (`/admin`)**
  - `GET /admin/agent-executions` — Inspect `AgentExecutions` traces
  - `GET /admin/claims/pending` — Queue of claims awaiting human approval

---

## 6. AI Agent Architecture & Workflow

Orchestrated via **LangGraph** as a directed stateful workflow (`InvestigationState`), with every node execution logged to `AgentExecutions`:

1. **Coordinator Agent (`coordinator`)**: Entry/exit orchestrator. Initializes `workflow_run_id`, routes to Vision/Description/Context nodes, handles partial failures (e.g., if no image is uploaded, skips Vision without failing), and aggregates final state.
2. **Vision Agent (`vision`)**: Invokes Gemini multimodal API on uploaded `ItemImages` to extract structured JSON (`ai_category`, `ai_colors`, `ai_brand`, `visible_features`) and image embedding.
3. **Description Agent (`description`)**: Processes written `description` + `title` via Gemini to normalize semantic attributes and generate `text_embedding` (`768`-dim).
4. **Context Agent (`context`)**: Deterministic computation of spatial distance (Haversine / campus zone proximity) and temporal proximity (`|lost_at - found_at|`).
5. **Matching Agent (`matching`)**: Queries `pgvector` for top-$K$ opposite-type candidates, computes normalized multi-signal scores, ranks candidates, and generates human-readable match explanations.
6. **Verification Agent (`verification`)**: When a claim is initiated, generates private verification questions grounded in `private_identifying_details` (without leaking them) and evaluates claimant answers into `consistent` / `partial` / `inconsistent`. **Never** auto-approves ownership.
7. **Recovery Agent (`recovery`)**: Dispatches `Notifications` (DB + WebSocket), tracks `Claims` state, and routes `pending_human_approval` claims to authorized staff/finders.

---

## 7. Matching Algorithm Design

We strictly separate **Similarity Scores**, **Match-Ranking Scores**, and **Ownership Verification Outcomes**:

- **Normalized Signals** (each in $[0.0, 1.0]$):
  - $S_{\text{img}}$: Cosine similarity of `image_embedding` (0 if either report lacks images, with weight redistributed).
  - $S_{\text{txt}}$: Cosine similarity of `text_embedding`.
  - $S_{\text{cat}}$: Exact/hierarchical category match ($1.0$ exact, $0.5$ parent category, $0.0$ mismatch).
  - $S_{\text{col}}$: Color overlap score.
  - $S_{\text{loc}}$: Spatial decay $\exp(-d / d_0)$ where $d$ is distance and $d_0$ is campus scale (e.g., 500m).
  - $S_{\text{time}}$: Temporal validity ($0.0$ if `found_at` is significantly before `last_seen_at` beyond tolerance; otherwise $\exp(-\Delta t / t_0)$).
  - $S_{\text{feat}}$: Overlap of extracted `visible_features`.
- **Match-Ranking Score:** Weighted linear combination of available signals, normalized by active weights so missing modalities (e.g., no photo) do not artificially penalize text-only reports.
- **Ownership Verification Outcome:** Determined *only* by `VerificationResponses` + human approval (`Claims.status = approved`). AI similarity is never treated as proof of ownership.

---

## 8. Authentication & Privacy Architecture

- **Authentication:** Email/password with Argon2/bcrypt hashing + short-lived JWTs.
- **RBAC:** `student` (create reports, submit claims), `staff` / `admin` (review claims, approve handovers, view audit logs).
- **Private Clues Protection:** `private_identifying_details` and `private_holding_details` are excluded from all public Pydantic response schemas (`LostReportPublic`, `FoundReportPublic`).
- **Secure Uploads:** Client requests a short-lived signed upload URL; backend validates MIME type (`image/jpeg`, `image/png`, `image/webp`) and max file size.
- **Auditability:** All agent runs (`AgentExecutions`), claim reviews, and recovery approvals are persisted with timestamps and actor IDs.

---

## 9. External API & Credential Requirements

- `GEMINI_API_KEY` — Google Gemini API (server-side only, never in `frontend/`).
- `DATABASE_URL` — PostgreSQL connection string with `pgvector` enabled.
- `SUPABASE_URL` & `SUPABASE_SERVICE_ROLE_KEY` (or S3 credentials) — For `ItemImages` storage.
- `JWT_SECRET_KEY` — Server-side signing key for auth tokens.

---

## 10. Development Dependencies

- **Backend (`pyproject.toml`):** `fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `asyncpg`, `pgvector`, `alembic`, `pydantic-settings`, `python-jose[cryptography]`, `passlib[bcrypt]`, `google-genai`, `langgraph`, `pytest`, `httpx`.
- **Frontend (`package.json`):** `react`, `react-dom`, `react-router-dom`, `typescript`, `tailwindcss`, `lucide-react`, `vite`.

---

## 11. Implementation Risks & Mitigations

1. **No local Docker:** Mitigate by using Supabase Postgres + Storage (or native Homebrew Postgres + `pgvector`).
2. **Gemini API rate limits / latency:** Mitigate by running `InvestigationState` asynchronously in background tasks and caching embeddings in `ItemCharacteristics`.
3. **Privacy leakage of private clues:** Mitigate with strict Pydantic output schemas and unit tests asserting private fields are absent from public endpoints.

---

## 12. Seven-Stage Development Roadmap

1. **Stage 1 — Foundation & Database:** Backend/frontend scaffolding, Postgres + `pgvector` schema, Alembic migrations, Auth & RBAC.
2. **Stage 2 — Core Reporting & Storage:** Lost/Found report CRUD, signed image upload URLs, public/private field separation.
3. **Stage 3 — AI Intelligence & LangGraph:** `GeminiService`, `VisionAgent`, `DescriptionAgent`, `ContextAgent`, `AgentExecutions` logging.
4. **Stage 4 — Matching Engine:** `MatchingAgent`, `pgvector` similarity queries, multi-signal ranking, explainable match breakdown.
5. **Stage 5 — Verification & Recovery:** `VerificationAgent`, `Claims` workflow, human-approved handover, `RecoveryRecords`.
6. **Stage 6 — Real-time & Frontend UI:** All 12 React pages, WebSocket notifications, Admin/Agent trace viewer.
7. **Stage 7 — End-to-End Verification & Demo:** Automated tests + full black-backpack hackathon demo walkthrough.

---

## 13. Recommended First Implementation Task

**Stage 1, Task 1:** Initialize `backend/` (FastAPI + `pyproject.toml` + `.env.example`) and `frontend/` (Vite + React + TypeScript + Tailwind), and set up the PostgreSQL + `pgvector` database connection with initial Alembic migrations for `Users`, `LostReports`, `FoundReports`, and `ItemCharacteristics`.
