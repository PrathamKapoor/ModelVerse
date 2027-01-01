# ModelVerse 1.0 RC5.3 — Free Runtime Inference & Correctness Closure

**Branch:** `modelverse-rc5.3` (descended from `modelverse-rc5.2` @ `fd47707834ef30ee723077cffd6da8bb1123c932`)  
**Production URL (`https://modelverse.prathkap.in/`):** Intentionally kept on RC5.2 (`dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX`) until real runtime credentials (`MODELVERSE_RUNTIME_*`) qualify the free runtime plane!

## 1. Two Strictly Isolated Resource Planes
- **Development plane (`models.toml`):** `ADAPTION_1_API_KEY` (`glm-5.2`), `ADAPTION_2_API_KEY` (`deepseek-v4.1-flash-1017`), `NIM_1..4_API_KEY`, Codex Sol Medium. Used solely for engineering/audit.
- **Product runtime plane (`runtime-models.toml` + `dissentra/runtime_providers.py`):**
  - Reads **ONLY** `MODELVERSE_RUNTIME_*` credentials (never resolves dev keys!).
  - Hard zero-cost enforcement: `allow_metered=True` and legacy metered flags raise `cost_policy` and **cannot** bypass admission.
  - Forbidden providers (`adaption`, `cerebras`) excluded from product runtime.
  - Allowlisted HTTPS base URLs only; zero redirects; provider-specific capabilities (`chat_template_kwargs` sent **only** to NVIDIA NIM, never Gemini or Groq!).
  - Durable SQLite account-wide quota/RPM/cooldown store (`modelverse_runtime_quota`) shared across models sharing one key.
  - Conservative cross-provider canonical family deduplication (`nim_super` + `nim_ultra` both map to `nemotron`).
  - Unknown token usage reported honestly as `None` (never silently `0`).
  - New redacted endpoints: `GET /v1/runtime/routes` and `GET /v1/runtime/sample`.

## 2. Correctness Closure (`N01–N15`)
- **N01 (P0):** Deep mode second pass preserves immutable `structured_evidence` (`test_n01_deep_second_pass_preserves_structured_conflict`).
- **N02 (P0):** Duplicate metric header columns (`Vendor | Cost | Cost | Currency`) map to all indices and block regardless of column order (`test_n02_duplicate_metric_columns_block_both_orders`).
- **N03 (P0):** Inline vs column currency mismatch (`80 USD` under `Currency: EUR`) and cross-source currency mismatches (`80 USD` + `150 EUR`) block with no guessed FX (`test_n03_currency_conflicts_block`).
- **N04 (P0):** Revision blocked with HTTP `409` while parent has pending Irys sync or pending outbox ops (`test_n04_revision_blocked_during_pending_sync`).
- **N05 (P1):** `independently_verified=True` requires semantic binding of candidate, metric, unit/currency, AND numeric value inside the quoted passage (`test_n05_row_verification_requires_full_semantic_binding`).
- **N06 (P1):** `/mo`, `/yr`, `/hr`, `per month`, `per year` normalized; prose period detection scoped strictly to metric/price lines so unrelated `"Annual staff training"` text never blocks (`test_n06_period_abbreviations_and_scoped_prose`).
- **N07 (P1):** Quarantined orphan rows (`S9`, duplicate ID, malformed) excluded from comparability computation (`test_n07_quarantined_row_excluded_from_comparability`).
- **N08 (P1):** Resumed Blackboard acknowledgement uses atomic `store.ack_outbox_and_save_if_generation()`.
- **N09 (P1):** `scripts/eval_rc51_challenge.py` uses a neutral `NEUTRAL_OBJECTIVE` with zero diagnostic title/outcome leakage.
- **N12 (P2):** `RecordedReplay.tsx` clamps `eventIdx` cleanly on version change (fixes `Event 45 / 43`).
- **N14 (P1):** `README.md` quickstart updated from stale `modelverse-rc4` to `modelverse-rc5.3`.
- **N15 (P1):** `submission/JUDGE-GUIDE.md` updated to package-relative links inside the extracted kit.

## 3. Truthful Readiness Matrix
| Surface | Status | Evidence / Blocker |
|---|---|---|
| Free runtime adapters & zero-cost guards | **IMPLEMENTED (simulated)** | Verified with injected `httpx.MockTransport` (`tests/test_rc53_free_runtime.py`); **awaiting real `MODELVERSE_RUNTIME_*` keys** for live qualification |
| Local live free inference | **AWAITING KEYS** | Blank entries added to `.env.example`; no dev keys reused |
| Correctness closure (`N01–N08`, `N09`, `N12`, `N14`, `N15`) | **IMPLEMENTED & TESTED** | `150/150` `pytest` (`MODELVERSE_LIVE_MCP=1`), `23/23` Quorum, `>=384` cross-scale + `>=96` same-unit SI checks, `Event 45 / 45 → Event 1 / 43` N12 clamp, `verify_rc52_showcase.cjs` `7/7` viewports + `200%` zoom |
| Local Connections UI runtime matrix | **IMPLEMENTED & SYNTAX-CHECKED** | `#/connections` renders `GET /v1/runtime/routes` (`7` routes, zero-cost enforced, `0` dev keys loaded) |
| Public recorded replay (`https://modelverse.prathkap.in/`) | **LIVE (RC5.2)** | Intentionally untouched at `dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX` until RC5.3 live runtime earns promotion |
| Public multi-user full approval (`G7`) | **HOLD** | Requires durable public queue/auth/custody; loopback FastAPI never exposed |
| Root `LICENSE` & portal submission | **OWNER ACTION** | Not auto-applied |
