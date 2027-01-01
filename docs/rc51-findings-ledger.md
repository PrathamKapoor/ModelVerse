# ModelVerse 1.0 RC5.1 — Findings Closure Ledger

**Branch:** `modelverse-rc5.1` (descended from `a2b484fc8c2b16b8e7acd8b828fe5ac4f3633116`, preserving entire history + RC4 fallback `71f807d`).  
**Audited Baseline:** `ModelVerse-RC5-Combined-Audit-and-UI-Kit.zip` (`SHA256SUMS.txt` verified `35/35`).

| ID | Priority | RC5 Baseline | RC5.1 Status | Evidence |
|---|---|---|---|---|
| E-R5-01 | P0 | Escalated adaptive approved disputed real board decision | **CLOSED** | `custody_policy="required"` + live snapshot check in `api.py` & `runner.py`; `test_e_r5_01_02_adaptive_requires_live_custody_and_rejects_disputed_board` passed on real Blackboard 1.1.0 MCP (HTTP `409`). |
| E-R5-02 | P0 | Deterministic adaptive skipped Irys sync | **CLOSED** | Zero-call adaptive syncs to Blackboard when `custody_policy="required"` (`real_irys_zero_call`: `irys="synced"`, `0` LLM calls, `200 human_approved`). |
| E-R5-03 | P0 | Real PDF table couldn't establish constraints | **CLOSED** | `_extract_table_measurements()` in `quorum.py` reads `pdfplumber` tables as first-class measurements (`real_pdf_table_can_establish_measurement`: `A pass 80 / B fail 200`, `selected="A"`). |
| E-R5-04 | P0 | 96-case matrix: `36/96` (`36` false advances, `24` abstentions) | **CLOSED** | Exact Decimal scientific notation, case-insensitive ISO currency (SI stays case-sensitive), natural language, plaintext tables, dispute propagation → **`96/96`** (`0` false advances, `0` false abstentions). |
| E-R5-05 | P0 | Request, passage & optional artifact tampering passed | **CLOSED** | Manifest `v2.0` binds `constraints`, `structured_evidence`, `corpus_full_digest`, passages, and ALL artifacts (`openings`, `reviews`, `revisions`, etc.). All tamper probes return `manifest_valid=false`, HTTP `409`. |
| E-R5-06 | P0 | Wrong locator / unrelated quote marked independent; duplicates accepted | **CLOSED** | `reconcile_structured_rows()` enforces exact locator + quote-at-locator, duplicate `row_id` quarantine, bounded Decimal, semantic quote-value binding, and `confirmed=True` (`test_e_r5_06_structured_provenance_quarantine`). |
| E-R5-07 | P0 | Wrong digest nested inside real Blackboard record approved | **CLOSED** | `api.py` parses nested JSON `content.digest`, recomputes canonical digest, rejects missing/duplicate/mismatched records (`test_e_r5_07_nested_blackboard_digest_mismatch_rejected`: HTTP `409`). |
| E-R5-08 | P1 | Unknown material comparability ignored | **CLOSED** | `audit_comparability()` blocks `unknown_vs_annual` (`incomplete_basis`) and mixed billing-period text (`period_untyped`). |
| E-R5-09 | P1 | Duplicate effective model votes picked A (`A,A,B`) | **CLOSED** | `decide()` groups ballots by revision `effective_model`/`family` (`test_e_r5_09_duplicate_family_tie_abstains`: `1-1` tie → `blocked`). |
| E-R5-10 | P1 | Pending outbox after resume; post-ack fault ambiguity | **CLOSED** | `store.ack_outbox_and_save_if_generation()` updates outbox+run atomically in ONE SQLite tx; collision check rejects mismatched `op_id` payload (`test_e_r5_10_atomic_ack_and_collision_rejection`). |
| E-R5-11 | P1 | 1-seat adaptive escalation failed after 3 calls | **CLOSED** | Pre-dispatch gate requires `>=3` seats, sources, and budget (`one_seat_adaptive_escalation`: `blocked/adaptive_insufficient_seats`, `0` invocations). |
| E-R5-12 | P1 | Queued/failed/cancelled runs labelled `verified` | **CLOSED** | Lifecycle-first `decision_class()` truth table returns `not_verified` for all non-terminal/failed/cancelled runs (`test_e_r5_12_truth_table`). |
| E-R5-13 | P1 | `--live-consent` missing; hypothetical `39` calls | **CLOSED** | `scripts/eval_rc51_challenge.py --live-consent --case-limit 6` implemented and executed against real free NVIDIA routes; results stored in `evidence/rc51-challenge-report.json`. |
| E-R5-14 | P1 | Lock-only CI skipped PDF tests; stale `1.0.0rc1` labels | **CLOSED** | Added `requirements-docs.txt`, updated CI workflow, updated API (`1.0.0rc5.1`), `package.json`, and `web-rc2/package.json`. |
| U-R5-01 | P1 | Below-fold visual disunity | **CLOSED** | Continuous Editorial Laboratory below-fold rebuild preserving exact RC3/RC4 hero & 5 Blender clips (`Silver #E2E2E2 / Paper #F5F5F5 / Ink #171717 / Violet #7350C2`). |
| U-R5-02 | P1 | Duplicate factory selectors | **CLOSED** | Single controlled Decision Factory rail (`B→C→D→E`, Clip A exclusively in hero). |
| U-R5-03 | P1 | Provenance buried; ambiguous 212→192 | **CLOSED** | Interactive `EvidenceOriginGraph` SVG+List toggle & `ThresholdRuler` (`212 → 192` vs `200` floor, explicit unresolved/approval blocked). |
| U-R5-04 | P1 | Prose essays & flat lineage | **CLOSED** | Semantic 3-column `CouncilDebateTable` + dark `#24212E` `IrysArchiveLineage` parent→child SVG with copyable hashes. |
| U-R5-05 | P1 | Tabs missing arrows/roving focus; small targets | **CLOSED** | WAI-ARIA `Arrow`/`Home`/`End` + roving `tabIndex` verified in Chromium on both tablists; `44px` min button heights (`seg-btn`, `eog-chip`, `btn-sm`). |
| U-R5-06 | P1 | No fresh multi-width browser pass | **CLOSED** | `scripts/verify_rc51_showcase.cjs` executed in real Chromium across 6 widths (`320..1920`) + `200%` zoom + reduced motion; fresh screenshots inspected. |
| G-R5-01 | P1 | Overbroad novelty claim | **CLOSED (scope narrowed)** | Positioning narrowed to *"Decisions that stay accountable when evidence changes."* Zero fabricated traction or AI superiority claims. |
| R-R5-01 | P0 rel | No official RC5.1 public replay URL | **UPDATED ON DEPLOY** | Deployed separately as `modelverse-rc51` without touching `modelverse-rc4` fallback or `main`. |
| R-R5-02 | P1 rel | RC4 screenshots/README unchanged | **CLOSED** | Fresh RC5.1 screenshots under `evidence/rc51-screenshots/`; `README.md` & `RELEASE-RC51.md` updated. |
| R-R5-03 | P0 cond | Root `LICENSE` absent; portal cutoff/terms unconfirmed | **OWNER ACTION REQUIRED** | Intentionally NOT auto-applied; owner must confirm Challenge 02 terms, deadline, and root LICENSE before submitting the portal entry. |
