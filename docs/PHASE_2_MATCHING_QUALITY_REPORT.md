# LostLens — Phase 2: Matching Quality & Reliability Report

**Product:** LostLens — *Lost less. Found faster.*  
**Date:** 2026-12-10  
**Gate 2 Status:** **PASS**

---

## 1. Matching Improvements Implemented

1. **Distinguished Lexical Fallback vs. Semantic Embeddings (`backend/app/services/matching/scoring.py`):**
   - Added `score_text_similarity_with_mode` returning `(score, mode)` where `mode` is `"embedding"`, `"lexical_fallback"`, or `"unavailable"`.
   - Reduced `"text_similarity"` weight from `0.30` to `0.15` when running in `"lexical_fallback"` mode and increased the minimum signal threshold (`>= 4` contributing signals) to earn `"strong_candidate"`.
   - Filtered generic Lost & Found stopwords (`lost`, `found`, `item`, etc.) in `_tokenize` so shared phrasing like `"Found Backpack"` vs `"Lost Backpack"` does not inflate lexical overlap.
2. **Contradiction & Missing-Evidence Separation (`scoring.py`, `engine.py`):**
   - Missing attributes (`None` / empty color) remain unpenalized (`contradiction_applied = False`).
   - Added `score_brand_conflict`, explicit color conflict (`color_score == 0.0`), and temporal contradiction (`temporal_score == 0.0`) checks, multiplying conflicting pairs by `0.78` and capping score at `0.70` so conflicting pairs cannot reach `"strong_candidate"`.
3. **Uncertainty-Aware Non-Sensitive Explanations (`explanations.py`):**
   - Explicitly differentiates `"high semantic description similarity"` from `"lexical keyword overlap (semantic embeddings unavailable)"` and appends uncertainty notes plus `"Ownership verification required before approval."`
4. **`pgvector` HNSW Candidate Retrieval + Potential Match Notifications (`candidate_retrieval.py`, `engine.py`, `reports.py`):**
   - `retrieve_candidates` now prioritizes `ItemCharacteristic.text_embedding.cosine_distance(...)` (`<=>`) on PostgreSQL when source embeddings exist, filling remaining slots with recent un-embedded eligible reports inside `date_window_days`.
   - `run_matching_for_report` emits deduplicated non-sensitive `"potential_match_found"` `Notification` rows when new matches are discovered, and marks candidates whose re-scored rank drops below `MIN_PERSIST_SCORE` as `"dismissed"`.
   - Added `dismiss_stale_matches_for_report` triggered when a report transitions to `closed`, `resolved`, `recovered`, `handed_over`, or `claimed`.
   - Updated `reports.py` (`create_lost_report`, `create_found_report`, `update_*_report`, `upload_report_image`, `delete_report_image`) to enqueue `"report_analysis"` (when `GEMINI_API_KEY` is configured) so descriptions/images automatically trigger analysis and chained matching.

---

## 2. Controlled Synthetic Evaluation Results (**PASS**)

Evaluated `tests/test_matching_evaluation.py::evaluate_benchmark` over a synthetic ground-truth benchmark covering all 11 required scenarios (strong genuine matches, weak matches, similar-looking different items, incorrect categories, missing colors, incomplete descriptions, contradictory brand/time/color attributes, far locations, duplicate reports, and insufficient evidence):

| Metric | Measured Result (Synthetic Evaluation) |
| :--- | :--- |
| **Precision** | `1.0000` |
| **Recall** | `1.0000` |
| **F1 Score** | `1.0000` |
| **False-Positive Rate (FPR)** | `0.0000` |
| **False-Negative Rate (FNR)** | `0.0000` |
| **Top-1 Accuracy** | `1.0000` |
| **Top-3 Accuracy** | `1.0000` |

> **Scope Distinction:** These metrics are measured on a controlled 21-pair synthetic benchmark (`test_matching_evaluation.py`), not an unlabelled production campus dataset.

---

## 3. Live Matching Reliability Verification (`pgvector` on Supabase)

Executed against live Supabase PostgreSQL (`aws-1-ap-northeast-1.pooler.supabase.com:5432`) with disposable reports and full cleanup:
- **Pgvector Retrieval & Idempotency:** Running `run_matching_for_report` twice returned the identical `MatchCandidate` ID (`score=0.96`, `tier=strong_candidate`) and persisted exactly `1` deduplicated `potential_match_found` notification.
- **Edit Re-Scoring:** Changing the candidate's category, color, and brand dropped its score from `0.96` down to `0.3783` cleanly without duplicate rows.
- **Stale Match Dismissal:** `dismiss_stale_matches_for_report` transitioned the open match candidate to `dismissed`.
- **Backend Regression Suite (`uv run pytest -v`):** **44/44 passed in 0.72s**.

---

## 4. Gate 2 Decision

**GATE 2: PASS.** Matching scoring, lexical fallback separation, `pgvector` candidate retrieval, notifications, stale candidate dismissal, and reliability regression tests all pass. Proceeding to **Phase 3: Recovery Coordination & Handover**.
