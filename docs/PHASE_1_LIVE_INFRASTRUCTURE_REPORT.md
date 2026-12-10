# LostLens — Phase 1: Live Infrastructure Activation Report

**Product:** LostLens — *Lost less. Found faster.*  
**Date:** 2026-12-10  
**Gate 1 Status:** **PASS (All Live Checks Verified)**

---

## Verification Summary

| Component | Status | Verification Method & Observed Evidence |
| :--- | :--- | :--- |
| **1A. Supabase PostgreSQL + `pgvector`** | **PASS (Live)** | Connected to Session Pooler (`aws-1-ap-northeast-1.pooler.supabase.com:5432`, `ssl="require"`, `statement_cache_size=0`); `pgvector 0.8.2` active; `/api/v1/ready` returned `200` (`status=ready`, `database=connected`) |
| **1A. Alembic & `claims` Schema** | **PASS (Live)** | Live `alembic_version` verified at `0009_recovery_coord` (includes `0008_claims_workflow`); 20 public tables verified; `claims` has 15 columns, 5 foreign keys, and 7 indexes including partial unique index `uq_active_claim_per_match_claimant` |
| **1B. Supabase Storage (`lostlens-images`)** | **PASS (Live)** | Synthetic `128x128` PNG uploaded (`200 OK`), read via authenticated endpoint (`326` bytes), public URL rejected (`400 Bad Request`), signed URL succeeded (`200 OK`) and failed after expiry (`400 Bad Request` after `3.5s`), deleted (`200 OK`), post-delete read raised `FileNotFoundError` |
| **1C. Gemini Vision, Description & Embeddings** | **PASS (Live)** | `gemini-3.5-flash-lite` structured vision & description calls returned `200 OK`; `gemini-embedding-001` returned `768` finite float dimensions (`200 OK`) |
| **1D. Full Intelligence Worker** | **PASS (Live)** | Idempotent `report_analysis` enqueue -> `process_one_job` (`FOR UPDATE SKIP LOCKED`) -> Gemini + Storage -> `ItemCharacteristic` (`completed`, `768` dims) -> chained `report_matching` -> `MatchCandidate` persisted (`0.5468`, `potential_match`), stale lock recovered, double-claim skipped, exponential backoff to `failed` verified, graceful loop cancel verified |
| **Focused Security & Storage/AI Suite** | **PASS** | `pytest tests/test_image_auth.py tests/test_intelligence.py tests/test_supabase_storage.py tests/test_worker.py` -> **12/12 passed in 0.37s** |

---

## 1. Environment & Connection Configuration (Redacted)

Inspected runtime settings via `app.core.config.get_settings()`:
- **Database Target (`DATABASE_URL`):** `aws-1-ap-northeast-1.pooler.supabase.com:5432` (Supabase Session Pooler, IPv4-compatible, `postgresql+asyncpg://`, SSL `require`).
- **`DATABASE_MIGRATION_URL`:** `None` (Alembic cleanly uses `DATABASE_URL` on Session Pooler).
- **Configured Integrations:** `gemini_api_key` (`True`), `supabase_url` (`True`), `supabase_service_role_key` (`True`), `supabase_storage_bucket` (`lostlens-images`), `storage_provider` (`auto`).
- **Existing Data Integrity:** Verified untouched row counts before and after disposable tests (`users=1, lost_reports=0, found_reports=0, claims=0, recovery_cases=0`).

---

## 2. Live Details Observed

1. **Supabase Storage Privacy & Lifecycle:**
   - Unauthenticated `GET /storage/v1/object/public/lostlens-images/{key}` returned `400 Bad Request`, proving the bucket is private.
   - Short-lived signed URL (`expires_in=2`) returned `200 OK` immediately and `400 Bad Request` after waiting `3.5s`.
   - `tests/test_image_auth.py` confirmed unauthenticated (`401`), non-owner same-campus student (`403`), cross-campus student/admin (`403`), and report owner / assigned `campus_admin` / `platform_admin` (`200`) enforcement.
2. **Event Loop Observation During Mixed Sync/Async Harness:**
   - Running FastAPI `TestClient(app)` inside an outer `asyncio.run(...)` triggers a cross-loop pool connection error (`RuntimeError: Future attached to a different loop`) on the module-level `engine`. Running FastAPI via `uvicorn` (or separate `TestClient` invocation) keeps a single loop and returns `/api/v1/ready` `200 OK` cleanly.
3. **Note for Phase 2 (Matching & Enqueueing):**
   - During 1D live worker execution, the analyzed lost report vs. unanalyzed found report produced score `0.5468` (`potential_match`) because only the lost report had a `text_embedding` while the found report fell back to `text=None` / lexical comparison and `brand` was only partially weighted. Phase 2 will inspect and strengthen `reports.py` auto-analysis enqueueing, `pgvector` candidate retrieval, scoring calibration, and potential match notifications.

---

## 3. Gate 1 Decision

**GATE 1: PASS.** All five Gate 1 prerequisites—Supabase PostgreSQL reachability, migration `0008`/`0009` schema verification, live Supabase Storage operations, live Gemini API operations, and live intelligence worker end-to-end execution—are verified against live infrastructure. Proceeding to **Phase 2: Matching Quality & Reliability**.
