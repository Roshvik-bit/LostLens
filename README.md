# LostLens

**Lost less. Found faster.**

- **Live Deployment:** https://lost-lens-mauve.vercel.app

LostLens is an AI-powered Lost & Found intelligence platform designed for **college campuses** (and extensible to larger public venues). It combines multimodal computer vision, semantic embeddings, multi-signal matching, private ownership verification, and coordinated item handover to reconnect lost belongings with their rightful owners.

---

## 1. Chosen Vertical

**Campus & Institutional Lost & Found Operations**
- **Target Personas:** Students/visitors reporting lost or found items, and Campus Administrators (`campus_admin`) / Platform Administrators (`platform_admin`) reviewing ownership claims and resolving handover disputes within campus-scoped boundaries.

---

## 2. Approach & Logic

1. **Privacy-First Separation:** Public report views never expose private identifying clues (`private_identifying_details`, `private_holding_details`), internal verification scores, or raw storage paths. Private clues are never sent to external LLM prompts.
2. **Multimodal & Semantic Intelligence:**
   - **Vision (`gemini-3.5-flash-lite`):** Extracts structured visible attributes (category, colors, materials, distinctive features) from uploaded photographs stored in private Supabase Storage (`lostlens-images`).
   - **Description & Embeddings (`gemini-3.5-flash-lite` + `gemini-embedding-001`):** Extracts structured item attributes and generates `768`-dimensional semantic text embeddings stored in PostgreSQL `pgvector` (`HNSW` cosine index). Text and image embedding spaces are kept strictly separated.
3. **Explainable Multi-Signal Matching:**
   - Combines 7 signals: `text_similarity` (cosine over `768`-dim embeddings, with weighted-down lexical fallback when embeddings are unavailable), `category_score`, `item_type_score`, `color_score`, `feature_score`, `temporal_score`, and `location_score`.
   - Missing attributes remain unpenalized, while contradicting color/brand/temporal evidence is damped so conflicting pairs cannot reach `strong_candidate`.
   - Generates non-sensitive explanations that explicitly disclose uncertainty and never treat similarity scores as proof of ownership.
4. **Durable Background Processing:** Uses a PostgreSQL-backed `IntelligenceJob` queue (`FOR UPDATE SKIP LOCKED`, idempotency keys, exponential retry backoff, stale-lock recovery) so API requests stay fast and jobs survive restarts.
5. **Ownership Verification & Handover:**
   - Claims are evaluated deterministically against private clues on the backend and escalated to campus-scoped administrators (`submitted` → `under_review` / `additional_information_required` → `approved` / `rejected`).
   - Approved claims enter `RecoveryCase` coordination (`initiated` → `coordination_pending` → `handover_scheduled` → `handover_in_progress` → `completed`), requiring dual confirmation and emitting immutable audit logs and notifications.

---

## 3. How the Solution Works

```text
User Registration / Login (Argon2id + HttpOnly JWT + CSRF)
  → Lost / Found Report + Private Clues + Image Upload (Supabase Storage)
  → Durable Worker (Gemini Vision + Description + 768-dim Embeddings)
  → pgvector Candidate Retrieval & 7-Signal Scoring → Potential Match Notification
  → Ownership Claim & Evidence → Deterministic Verification + Admin Review
  → Recovery Coordination → Safe Campus Arrangement → Dual Handover Confirmation → Completed
```

### Tech Stack
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS (`frontend/`)
- **Backend:** Python 3.12, FastAPI, SQLAlchemy Async, Alembic (`backend/`)
- **Database & Storage:** Supabase PostgreSQL (`pgvector`) + private Supabase Storage (`lostlens-images`)
- **AI:** Google Gemini API (`google-genai` SDK)

### Quick Start
- **Backend:**
  ```bash
  cd backend && uv sync && uv run alembic upgrade head
  uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
  uv run python -m app.workers.intelligence_worker
  ```
- **Frontend:**
  ```bash
  cd frontend && npm ci && npm run dev
  ```
- **Tests:**
  - Backend: `cd backend && uv run pytest -v` (`48` tests)
  - Frontend: `cd frontend && npm test` (`16` tests)

---

## 4. Assumptions Made

- **Campus Isolation:** Users and reports are scoped by `campus_id`; `campus_admin` reviewers can only access claims, images, and recovery cases within their assigned campus.
- **External Credentials:** Live AI analysis and cloud storage require `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `DATABASE_URL` configured via `.env` (never committed to Git).
- **Email Delivery Boundary:** Password-reset requests (`POST /api/v1/auth/password-reset-request`) implement a non-enumerating boundary pending an external transactional email provider.
- **Human-in-the-Loop Approval:** AI matching ranks candidates, but final claim approval and disputed handover resolution always require authorized human review.

---

## 5. Documentation

Full stage and verification reports are available in `docs/`, including [LOSTLENS_MASTER_COMPLETION_REPORT.md](docs/LOSTLENS_MASTER_COMPLETION_REPORT.md) and [SMART_ENTRY_ROUTING_IMPLEMENTATION_REPORT.md](docs/SMART_ENTRY_ROUTING_IMPLEMENTATION_REPORT.md).
