# ModelVerse 1.0 RC5.3 — Product Runtime Pool & Correctness Closure

**Branch:** `modelverse-rc5.3` (descended from `modelverse-rc5.2` @ `fd47707834ef30ee723077cffd6da8bb1123c932`)  
**Production URL (`https://modelverse.prathkap.in/`):** Intentionally kept on RC5.2 (`dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX`) until real `MODELVERSE_RUNTIME_*` credentials qualify live runtime inference. Zero new Vercel projects created.

## 1. Strictly Isolated Resource Planes
- **Development plane (`models.toml`):** `ADAPTION_1_API_KEY` (`glm-5.2`), `ADAPTION_2_API_KEY` (`deepseek-v4.1-flash-1017`), `NIM_1..4_API_KEY`, Codex Sol Medium, Gemini Helium orchestrator. **Never** loaded or used by product runtime.
- **Product runtime plane (`runtime-models.toml` + `dissentra/runtime_providers.py`):**
  - Reads **exclusively** `MODELVERSE_RUNTIME_*` credentials (8 dedicated variables in gitignored `.env` & blank placeholders in `.env.example`).
  - **7 configured routes:**
    - `nvidia_1`: `z-ai/glm-5.3-flash` (`glm`, primary council, hard zero-cost)
    - `nvidia_2`: `nvidia/nemotron-3.5-super-vl-120b-a12b` (`nemotron`, primary council, hard zero-cost)
    - `gemini_free`: `gemini-helium` (`gemini`, primary council, free-tier only, fallbacks `gemini-3.8-flash` / `gemini-3.5-flash-lite`, **no paid grounding**)
    - `adaption_deepseek`: `deepseek-v4.1-flash-1017` (`deepseek`, primary council, **authorized metered runtime**, separate `MODELVERSE_RUNTIME_ADAPTION_*` daily/per-run spend caps + kill switch + **zero auto-retry on uncertain dispatches**)
    - `openrouter_glm_free`: `z-ai/glm-5.3-20260816:free` (`glm`, **replacement for `nvidia_1` only — never an extra GLM vote**, explicit `:free` + `allow_fallbacks: false`; verify dated snapshot via live `/api/v1/models`)
    - `cloudflare_gemma`: `@cf/google/gemma-4-26b-a4b-it` (`gemma`, bounded evidence extraction & verification, hard zero-cost)
    - `groq_reserve`: `openai/gpt-oss-120b` (`gpt-oss`, low-priority reserve, hard zero-cost)
  - Hard controls: allowlisted HTTPS hosts only, zero redirects, per-route circuit breaker, durable SQLite RPM/day quota (`modelverse_runtime_quota`), separate SQLite metered spend ledger (`modelverse_runtime_spend`), structured JSON/Pydantic validation, secret redaction, `None` (never `0`) for unknown token usage.
  - Redacted endpoints: `GET /v1/runtime/routes` (status, role, family, pricing policy, circuit breaker, Adaption limits) and `GET /v1/runtime/sample`.
  - Setup & registry docs: [`docs/rc53-runtime-setup.md`](docs/rc53-runtime-setup.md) and [`docs/rc53-runtime-registry.json`](docs/rc53-runtime-registry.json).
  - Task-based live qualifier: [`scripts/qualify_runtime_providers.py`](scripts/qualify_runtime_providers.py) (writes redacted `evidence/rc53-runtime-qualification.json`).
  - **No new third-party dependencies** required (stdlib + existing pinned `httpx==0.29.0` & `pydantic==2.14.4`).

## 2. Correctness Closure (`N01–N15`)
- **N01 (P0):** Deep mode second pass preserves immutable `structured_evidence`.
- **N02 (P0):** Duplicate metric header columns block regardless of column order.
- **N03 (P0):** Inline vs column currency mismatch and cross-source currency mismatch block without guessed FX.
- **N04 (P0):** Revision blocked with HTTP `409` while parent has pending Irys sync or pending outbox ops.
- **N05 (P1):** `independently_verified=True` requires full semantic binding (candidate, metric, unit/currency, numeric value) inside quoted passage.
- **N06 (P1):** `/mo`, `/yr`, `/hr`, `per month`, `per year` normalized; prose period detection scoped strictly to metric/price lines.
- **N07 (P1):** Quarantined rows excluded from comparability computation.
- **N08 (P1):** Resumed Blackboard acknowledgement uses atomic `store.ack_outbox_and_save_if_generation()`.
- **N09 (P1):** Neutral `NEUTRAL_OBJECTIVE` in `scripts/eval_rc51_challenge.py`.
- **N12 (P2):** `RecordedReplay.tsx` clamps `eventIdx` cleanly on version change (`Event 45 / 45 → Event 1 / 43`).
- **N14 (P1):** `README.md` quickstart updated to `modelverse-rc5.3`.
- **N15 (P1):** `submission/JUDGE-GUIDE.md` uses package-relative links.

## 3. Truthful Readiness Matrix
| Surface | Status | Evidence / Blocker |
|---|---|---|
| Runtime pool, isolation, circuit breaker, spend caps, replacement routing | **IMPLEMENTED (simulated)** | Verified with injected `httpx.MockTransport` (`tests/test_rc53_free_runtime.py`); **awaiting owner `MODELVERSE_RUNTIME_*` keys** for live authenticated qualification |
| Live authenticated provider qualification (`evidence/rc53-runtime-qualification.json`) | **PENDING OWNER KEYS** | All 8 dedicated runtime vars created empty in gitignored `.env` and `.env.example`; zero dev keys reused |
| Correctness closure (`N01–N09`, `N12`, `N14`, `N15`) | **IMPLEMENTED & TESTED** | Verified locally + remote CI |
| Local `#/connections` runtime status table | **IMPLEMENTED** | Renders `GET /v1/runtime/routes` with role, family, pricing tier, and status |
| Public recorded replay (`https://modelverse.prathkap.in/`) | **LIVE (RC5.2)** | Untouched at `dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX` until RC5.3 live runtime earns promotion |
| Public multi-user live inference (`G7`) | **HOLD** | Requires durable public queue/auth/custody; loopback FastAPI never exposed |
| Root `LICENSE` & portal submission | **OWNER ACTION** | Not auto-applied |
