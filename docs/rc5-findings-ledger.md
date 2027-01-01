# ModelVerse 1.0 RC5 — Engineering Hardening Ledger (`E01–E09`)

- **Base RC1:** `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`main`, `modelverse-v1`, Pages fallback)
- **Base RC2:** `67f5d0eeb09666416128db767fc8173ae22faffc` (`modelverse-rc2`, CI `53118159877`)
- **Base RC3:** `af17bd244c160218ec1225319b29f87de4efe4fe` (`modelverse-rc3`, CI `53137447841`, Vercel `https://modelverse-rc3.vercel.app/`)
- **Base RC4:** `71f807dea6905154de4d9546b6c46e235898872a` (`modelverse-rc4`, CI `53143493438`, Vercel `https://modelverse-rc4.vercel.app/` preserved untouched)
- **Active branch:** `modelverse-rc5`

## Engineering Hardening Corrections (`E01–E09`)

| ID | Requirement | RC5 Implementation | Verification | Status |
|---|---|---|---|---|
| E01 | Unified decision integrity + 6 explicit decision classes | `decision_class()` (`unverified_baseline`, `deterministically_verified`, `model_assisted_verified`, `blocked`, `human_approved`, `awaiting_persistence`) & unified `verify_record_consistency()` on `verified`/`deep`/`adaptive` (`dissentra/api.py`) | `test_e01_all_six_decision_classes` + `test_e04` | IMPLEMENTED_VERIFIED |
| E02 | First-class `StructuredRow` inputs to Quorum | `reconcile_structured_rows()` verifies quotes verbatim against text & `pdfplumber` tables, preserves original values, never lets edited rows count as independent proof, and propagates conflicts to `unknown` (`dissentra/quorum.py`, `dissentra/runner.py`) | `test_e02_structured_row_edit_never_becomes_independent_and_flags_conflict` + `CH06` | IMPLEMENTED_VERIFIED |
| E03 | Server-side comparability enforcement | `audit_comparability()` enforces `currency`, `tax_basis`, `period`, `quantity_basis`, `test_scope`, and `test_conditions` server-side; propagates incompatible metrics to `unknown` (`dissentra/quorum.py`, `dissentra/schemas.py`) | `test_e03_server_side_comparability_blocks_mixed_conditions` + `CH02` | IMPLEMENTED_VERIFIED |
| E04 | Complete 9-step adaptive routing state machine | Explicit `steps`, `route_reason_code`, `model_calls_avoided_estimate`, `comparability_issue_count`, `structured_conflict_count` recorded on `routing_trace` & `decision` (`dissentra/runner.py`) | `test_e04_adaptive_records_full_routing_state_machine_and_manifest` | IMPLEMENTED_VERIFIED |
| E05 | Fail-closed Blackboard custody verification | `review()` fails closed with HTTP `409` if expected `decision` record is **absent** on Blackboard or `dossier_digest` mismatches (`dissentra/api.py`) | `test_e05_missing_blackboard_decision_record_fails_closed` | IMPLEMENTED_VERIFIED |
| E06 | Atomic run-state CAS + transactional outbox | `store.save_with_outbox_if_generation()` commits run update AND `modelverse_outbox` row inside one `BEGIN IMMEDIATE` transaction (`dissentra/store.py`, `dissentra/api.py`) | `test_e06_atomic_run_and_outbox_commit_rolls_back_on_stale_gen` + live `T25` | IMPLEMENTED_VERIFIED |
| E07 | Concurrency & durable metered reservations | Generation CAS across independent connections (`save_if_generation`), durable `modelverse_admissions` states (`reserved`/`dispatched`/`failed_known`/`uncertain`/`settled`), never auto-retries unknown paid calls (`dissentra/store.py`, `dissentra/usage.py`, `dissentra/runner.py`) | `test_rc4_sql_cas`, `test_rc4_durable_reservations`, `100/100` F04 interleavings | IMPLEMENTED_VERIFIED |
| E08 | Model-family independence tracking | `model_family()` & `independence_summary()` distinguish seat count vs distinct models vs distinct model families (`shared_family_warning`) and save `independence` artifact (`dissentra/runner.py`) | `test_e08_duplicate_nemotron_vl_seats_flagged_as_shared_family` | IMPLEMENTED_VERIFIED |
| E09 | Versioned integrity manifest + adversarial controls | `INTEGRITY_MANIFEST_VERSION = "1.0"`, `build_integrity_manifest()`, `verify_integrity_manifest()`, and `GET /v1/runs/{run_id}/manifest` (`dissentra/api.py`) | `test_e09_integrity_manifest_adversarial_controls` (4 negative controls) | IMPLEMENTED_VERIFIED |
| SEC | Indirect prompt-injection resistance | Untrusted document instructions inside source text cannot override hard constraints or budgets | `test_security_indirect_prompt_injection_cannot_override_hard_constraints` + `CH04` | IMPLEMENTED_VERIFIED |

## Real-World Evaluation & Honest Scope
- **Retained 100-case independent Decimal oracle:** `evidence/rc4-benchmark-100.json` (deterministic regression suite; `human_annotated_count=0`).
- **New 6-case realistic RC5 challenge suite (`scripts/eval_rc5_challenge.py` → `evidence/rc5-challenge-report.json`):** covers procurement, technical specs, and research DOI conflicts — **`6/6` exact**, `0` hard-constraint violations, `0` false approvals, `0` false rejections, `4/4` correct abstentions, **`39` estimated model calls avoided** via deterministic-first routing. Explicitly discloses `live_ai_arms: NOT_RUN_HERE` (zero fake constant-Alpha AI baseline claims!).
- **Optional OCR & PDF.js:** NOT claimed as implemented; image-only PDFs return explicit `HTTP 422` (*"No OCR is performed"*), and provenance uses exact `P{page}:L{line}` text locators + `pdfplumber` table bounding boxes.
