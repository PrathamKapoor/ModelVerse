# ModelVerse 1.0 RC4 — Findings & Release Ledger (`F01–F15`, `V01–V12`)

- **Base RC1:** `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`main`, `modelverse-v1`, Pages fallback)
- **Base RC2:** `67f5d0eeb09666416128db767fc8173ae22faffc` (`modelverse-rc2`, CI `53118159877` green)
- **Base RC3:** `af17bd244c160218ec1225319b29f87de4efe4fe` (`modelverse-rc3`, CI `53137447841` green, Vercel `dpl_9zenAKRUwi5yYBUiEzVUMjwaQF5V` preserved untouched)
- **Active branch:** `modelverse-rc4`

## Engineering Findings (`F01–F15`)

| ID | RC4 Implementation / Closure | Evidence & Honest Limits | Status |
|---|---|---|---|
| F01 | Exact case-sensitive SI symbols + `Decimal` conversion (`dissentra/quorum.py`) | `test_f01` (`>=384` cross-scale + `>=96` same-unit, `0` false accepts) + 250 seeded property invariants (`test_rc4_seeded_property_invariants`) | IMPLEMENTED_VERIFIED |
| F02 | Canonical DOI identity normalization (`dissentra/quorum.py`) | `test_f02` + 50 seeded DOI alias permutations | IMPLEMENTED_VERIFIED |
| F03 | Durable dispatch-specific reservations (`dissentra/usage.py`, `dissentra/runner.py`) | `test_f03` (both completion orders) + `test_rc4_durable_reservations_survive_restart_and_block_unknown_retry` (`mark_dispatched`, `has_unknown_for_attempt`, `mark_failed_known`) | IMPLEMENTED_VERIFIED |
| F04 | SQLite transactional `generation` CAS + `modelverse_outbox` (`dissentra/store.py`, `dissentra/api.py`) | `test_rc4_sql_cas_rejects_stale_generation_across_connections`, `test_rc4_additive_migration_adds_generation_and_outbox`, `100/100` in-process interleavings | IMPLEMENTED_VERIFIED |
| F05 | Oversize conflicting measurements preserved as `unknown` | `test_f05` boundary pairs | IMPLEMENTED_VERIFIED |
| F06 | Case-insensitive candidate canonicalization on materiality | `test_f06` (`Delta`/`delta`/`DELTA`) | IMPLEMENTED_VERIFIED |
| F07 | Credential-free persistence-only recovery (`persistence_only=True`) | `test_f07` | IMPLEMENTED_VERIFIED |
| F08 | Aligned `test_irys_recovery.py` fixture + negative control | `2/2` consecutive live `T25` runs + `test_f08` negative control (live MCP not run on credential-free GH Actions runner) | PARTIAL_LOCAL_LIVE_VERIFIED |
| F09 | Atomic version filter reset (`RecordedReplay.tsx`) | `verify_rc4_showcase.cjs` (`v2->v1` resets to `13/13` claims) | IMPLEMENTED_VERIFIED |
| F10 | Hash-synced storyboard/tab routes across click, reload, Back, Forward | `verify_rc4_showcase.cjs` (`goBack`, `goForward`, `reload` all verified) | IMPLEMENTED_VERIFIED |
| F11 | Hardened static replay checker + `/ModelVerse/` subpath mount | `build_static_replay.py --check --mount` + `test_f11` (2 corrupt controls fail) + `/ModelVerse/` subpath mount in `verify_rc4_showcase.cjs` | IMPLEMENTED_VERIFIED |
| F12 | Independent Decimal feasibility oracle (100 cases, 3 domains) | `scripts/eval_rc4_benchmark.py` -> `100/100` Quorum vs `33/100` simulated plurality (`47` false approvals) vs `60/100` always-abstain. **`human_annotated_count: 0` (independent human annotation & 6-arm live paid sweep remain open).** | PARTIAL_PROGRAMMATIC_ORACLE |
| F13 | Separate read-only RC4 Vercel deployment | Live at **`https://modelverse-rc4.vercel.app`** (`dpl_J3PYQknrohkYdcwWCeVjcWVyX4jC`, anonymous HTTP `200`, `index.html` SHA-256 `614eca69...`). RC3 (`modelverse-rc3.vercel.app`) & Pages (`0c98401a`) untouched | IMPLEMENTED_VERIFIED |
| F14 | Native `<dialog>` Tab/Shift+Tab trap & Escape focus restore | `verify_rc4_showcase.cjs` across `320, 390, 768, 1366, 1920px` | IMPLEMENTED_VERIFIED |
| F15 | Pinned `git checkout modelverse-rc4` + consistent `127.0.0.1:8765` | `web-rc2/src/App.tsx`, `README.md`, `scripts/browser-modelverse.cjs` | IMPLEMENTED_VERIFIED |

## New RC4 Features
- **Durable SQL CAS & Outbox:** `runs.generation` additive migration + `save_if_generation()` + `modelverse_outbox` + `GET /v1/runs/{run_id}/outbox`.
- **Compare Documents Local Workflow (`#/compare`):** `dissentra/web/compare.js` + `pdfplumber 0.11.11` bounded table & `bbox` extraction (`pypdf 7.4.2` fallback) + editable structured evidence rows (`StructuredRow`) + comparability warnings (`tax_basis`, `period`, `test_scope`, `currency`). **Honest limit:** no `PDF.js` visual canvas overlay and no local OCR (`HTTP 422` explicit refusal).
- **Adaptive Deterministic-First Routing (`mode="adaptive"`):** `0` LLM calls when structured hard constraints resolve cleanly or `consent=false`; explicit `routing_trace` persisted on decision & artifacts.
- **Public Replay Version-Bound Exports:** `Export v{n} JSON` + `Export v{n} Memo` inside `RecordedReplay.tsx` (sanitized derived public replay report, zero inference/keys).
- **Real Submission Deliverables:** `ModelVerse-RC4-Pitch.pptx`, `ModelVerse-RC4-Pitch.pdf`, `ModelVerse-RC4-Demo-90s.mp4`, `ModelVerse-RC4-Fallback-30s.mp4`, `ModelVerse-RC4-Offline-Replay.zip`, `ModelVerse-RC4-Submission-Kit.zip`, `SHA256SUMS.txt`.
