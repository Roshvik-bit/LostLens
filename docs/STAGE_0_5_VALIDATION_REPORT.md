# LostLens — Stage 0.5: Architecture Validation & Technical Audit

**Audit Date:** 2026-12-10  
**Audited Documents:** `README.md`, `docs/STAGE_0_ARCHITECTURE.md`  
**Audit Scope:** Technical feasibility, runtime compatibility, LangGraph agent contracts, matching engine math, database/security posture, and hackathon readiness.  
**Result:** **PASS WITH CONDITIONS**

---

## 1. Issues Discovered

1. **Python 3.14.7 Ecosystem Risk (Critical):**  
   The local environment runs `Python 3.14.7`. Core stack packages with native C/Rust extensions (`pydantic-core`, `asyncpg`, `cryptography`, `pgvector` bindings, and `langgraph` transitive dependencies) frequently lag behind bleeding-edge Python minor releases for prebuilt wheels, risking build failures during `pip`/`uv` installation.
2. **Node.js v26.8.2 Bleeding-Edge Risk (Moderate):**  
   `Node v26.8.2` is newer than the current LTS line. Some Vite/Tailwind/PostCSS native plugins (e.g., `lightningcss`, `esbuild`) may emit engine warnings or require fallback builds.
3. **Polymorphic Foreign Key Gap in `ItemImages` & `ItemCharacteristics` (Moderate):**  
   Using `(report_type, report_id)` prevents PostgreSQL from enforcing native `FOREIGN KEY` constraints, risking orphaned rows if a report is deleted.
4. **Missing `claim_id` Link on `VerificationQuestions` (Moderate):**  
   `VerificationQuestions` currently links only to `match_id`. Linking directly to `claim_id` (FK -> `Claims.id`) is cleaner because verification is scoped to a specific claimant's `Claim`, not just the `MatchCandidate`.
5. **Missing `AuditLogs` Table (Low/Moderate):**  
   Stage 0 requires audit logs for important actions (claim approvals, rejections, role changes), but `AgentExecutions` only logs AI workflow runs.
6. **Image Embedding Clarification (Moderate):**  
   Gemini's text embedding models (`text-embedding-004` / `gemini-embedding-001`) produce 768-dim text vectors, whereas multimodal image-to-image similarity requires either a multimodal embedding endpoint or structured visual-attribute + caption-embedding comparison. This must be explicit in Stage 3.

---

## 2. Corrections Made

- **No changes** were made to `README.md` or the approved product scope.
- All schema, runtime, and agent-contract refinements are documented below as **Stage 1 implementation conditions** so `docs/STAGE_0_ARCHITECTURE.md` remains intact as the baseline.

---

## 3. Dependency Compatibility Recommendations

### Backend (Python)
- **Recommended Python:** **Python 3.12.x** (provisioned cleanly via `uv`, which is already installed at `/Users/roshvik/.local/bin/uv`).
- **Why not Python 3.14.7:** Python 3.12 has full prebuilt wheel coverage for `fastapi`, `pydantic>=2.9`, `langgraph`, `google-genai`, `asyncpg`, `sqlalchemy>=2.0`, `pgvector`, and `passlib[bcrypt]`.

### Frontend (Node.js)
- **Recommended Node.js:** **Node 22 LTS** (or `v26.8.2` with `--legacy-peer-deps` only if needed, though Node 22 LTS is safer for `vite` + `tailwindcss`).
- **Recommended Stack Versions:** `react@^19`, `react-dom@^19`, `typescript@~5.7`, `vite@^6`, `tailwindcss@^3.4` (or `@tailwindcss/vite` v4).

---

## 4. Validated Agent Architecture (LangGraph)

The 7-agent architecture maps cleanly to a **LangGraph `StateGraph`** using a shared `InvestigationState` (`TypedDict`) with Postgres/memory checkpointing and `AgentExecutions` logging on every node entry/exit.

| Agent | Execution Type | Input Schema | Output Schema | Responsibility | Required Tools | Failure Handling |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Coordinator** | Deterministic | `report_id`, `report_type`, `workflow_run_id` | `InvestigationState` (aggregated) | Initializes state, routes to Vision/Description/Context, handles partial failures, finalizes run. | LangGraph router, `AgentExecutions` logger | Catches node exceptions, marks `status=failed` in `AgentExecutions`, allows partial completion (e.g., text-only if Vision fails). |
| **Vision** | LLM (Gemini Multimodal) | `image_urls[]`, `report_id` | `ai_category`, `ai_colors[]`, `ai_brand`, `visible_features[]`, `image_caption` | Analyzes uploaded photos and extracts structured visual attributes. | `GeminiService.analyze_image()` | Skips gracefully if `image_urls` is empty; retries 2x on transient 429/503; falls back to text-only matching. |
| **Description** | LLM + Embedding API | `title`, `description`, `category`, `color` | `semantic_summary`, `text_embedding[768]` | Normalizes written text and generates semantic embedding. | `GeminiService.embed_text()` | Retries 2x on API timeout; if embedding fails, flags report for retry without crashing DB write. |
| **Context** | Deterministic | `lat`, `lng`, `timestamp`, candidate `lat/lng/timestamp` | `location_score`, `temporal_score`, `distance_meters`, `time_delta_hours` | Computes Haversine distance and temporal validity. | Pure Python math | If `lat/lng` is null, falls back to campus zone string match or neutral `0.5` weight redistribution. |
| **Matching** | Deterministic + Vector DB | `ItemCharacteristics`, `Context` outputs | `MatchCandidates[]` (ranked + `explanation`) | Queries `pgvector` top-$K$, computes normalized multi-signal score, writes `MatchCandidates`. | `pgvector` HNSW query, `MatchingEngine` | Returns empty list if no candidates pass minimum threshold; never fabricates matches. |
| **Verification** | LLM (Gemini) | `private_identifying_details`, `Claim` answers | `VerificationQuestions[]`, `ai_consistency_flag` | Generates private questions without leaking clues; evaluates answers (`consistent`/`partial`/`inconsistent`). | `GeminiService.generate_questions()`, `evaluate_answers()` | **Never** auto-approves `Claims`; always routes to `pending_human_approval` on completion. |
| **Recovery** | Deterministic | `MatchCandidates`, `Claims`, `user_id` | `Notifications`, `RecoveryRecords` | Sends DB + WebSocket alerts, tracks claim state, enforces human-approved handover. | DB writer, WebSocket manager | Persists `Notifications` in DB even if WebSocket client is offline. |

**Coordinator State & Retries:**  
`Coordinator` uses LangGraph conditional edges: `start -> [vision (if images), description] -> context -> matching -> recovery`. Transient Gemini API errors use exponential backoff (max 2 retries); permanent failures are recorded in `AgentExecutions.error_message` without blocking the user's report submission.

---

## 5. Validated Matching Strategy

- **7 Normalized Signals** (each $\in [0.0, 1.0]$):
  1. `image_similarity` (visual/caption embedding cosine similarity)
  2. `text_similarity` (`text_embedding` cosine similarity)
  3. `category_score` (exact `1.0`, parent `0.5`, mismatch `0.0`)
  4. `color_score` (normalized color overlap)
  5. `location_score` ($\exp(-d / 500\text{m})$)
  6. `temporal_score` ($0.0$ if found significantly before lost; else $\exp(-\Delta t / 72\text{h})$)
  7. `feature_score` (overlap of `visible_features`)
- **Missing Modalities & Incomplete Data:**  
  If either report lacks images, `image_similarity` is excluded and its weight is redistributed proportionally across active signals:
  $$\text{RankScore} = \frac{\sum_{i \in \text{active}} w_i S_i}{\sum_{i \in \text{active}} w_i}$$
- **Conflicting Evidence:**  
  Hard mismatches (e.g., `category_score == 0.0` or impossible timeline) apply a multiplicative penalty or exclude the candidate, and are surfaced in `MatchCandidates.explanation`.
- **Non-Probabilistic Guarantee:**  
  `overall_rank_score` is strictly a **ranking heuristic** for ordering candidates, never a calibrated probability of ownership.

---

## 6. Security & Database Audit

- **12 Core Tables:** Validated. Add `AuditLogs` (`id`, `actor_id`, `action`, `entity_type`, `entity_id`, `metadata`, `created_at`) and add `claim_id` FK to `VerificationQuestions`.
- **Polymorphic FKs:** For `ItemImages` and `ItemCharacteristics`, enforce referential integrity in the service layer (or use nullable `lost_report_id` / `found_report_id` with a `CHECK` constraint).
- **pgvector & HNSW:** `vector(768)` with `hnsw (embedding vector_cosine_ops)` is appropriate for campus-scale datasets.
- **Row-Level Security & Private Clues:**  
  - `private_identifying_details` and `private_holding_details` must be stripped by Pydantic response schemas (`LostReportPublic`, `FoundReportPublic`) on all public/browse endpoints.
  - Only `staff`/`admin` or the verified `finder`/`owner` (post-approval) may access handover details.
- **Signed Upload URLs:** Backend must generate short-lived signed URLs, enforce `image/jpeg`, `image/png`, `image/webp` MIME types, and cap file size (e.g., 5 MB).

---

## 7. Hackathon Readiness

- **External Services Required:** Google Gemini API (`GEMINI_API_KEY`), PostgreSQL + `pgvector` (Supabase free tier or local Homebrew), Supabase Storage (free tier).
- **Cost & Rate Limits:** Gemini free/low-tier rate limits are sufficient for hackathon demos if embeddings are cached in `ItemCharacteristics` and not recomputed on every search.
- **Essential MVP vs. Optional:**
  - *Essential MVP:* Auth, Lost/Found reporting with image upload, Gemini Vision + Description + Embedding, `pgvector` Matching, Private Verification Q&A, Human Approval, Recovery Record, WebSocket/DB Notifications.
  - *Optional (post-MVP):* Map-pin UI, multi-campus tenancy, email/SMS notifications.

---

## 8. Final Recommendation for Stage 1

**Decision: PASS WITH CONDITIONS**

LostLens is technically sound and ready for **Stage 1 (Foundation & Database)** provided the following conditions are followed:
1. Pin backend Python to **3.12.x** using `uv` (do not use system Python 3.14.7).
2. Add `claim_id` FK to `VerificationQuestions` and add `AuditLogs` table in Stage 1 migrations.
3. Enforce strict Pydantic public/private schema separation from day one.
