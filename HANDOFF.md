# ModelVerse engineering handoff

The release branch descends directly from the published Dissentra commit `e41003fb58e3e642accf67b654c92362af82ceef`. GitHub renamed the same repository to [PrathamKapoor/ModelVerse](https://github.com/PrathamKapoor/ModelVerse). An authenticated read verified that repository ID 1520151808 and the base `main` SHA stayed the same. Old and new Git URLs resolved to the same branch during verification. Local backup branches, tags, and unrelated projects were preserved.

## Reproduce

- Use the [README](README.md) to install locked dependencies and the pinned Irys bundle, then run `python -m modelverse`. `python -m dissentra` is the compatibility alias.
- Use **Explore recorded case** for the read-only archive. Use the procurement fixture and authorized credentials to run a live decision.
- Shut down the serving process before an offline backup. `python -m modelverse.state backup SOURCE DESTINATION` verifies a new snapshot. Restore to a new directory with `python -m modelverse.state restore BACKUP NEW_STATE`, then select it with `MODELVERSE_DATA_DIR`. Roll back by selecting the prior directory and prior source revision.
- The existing `.dissentra/data` default and `DISSENTRA_DATA_DIR` work without a move. Irys keys and record IDs keep their historical namespace for idempotency.
- Use [the container profile](submission/LOCAL-CONTAINER.md) only on loopback. Confirm exact hosted and CI results separately.

## Evidence and next actions

- [Worker and usage record](evidence/modelverse-live/worker-usage.json) separates actual calls, model proposals, cost units and test execution. Provider balances were not reported. The private campaign checkpoint holds original packets and attempts.
- [Verification ledger](TEST-RESULTS.json), [traceability](engineering/MODELVERSE-TRACEABILITY.md) and [release gates](RELEASE.md) map actual results to source and evidence.
- The participant dashboard remains the authority for cutoff, reuse, licensing, and required fields. Submit only when these conditions are verified. [Submission kit](submission/README.md)
- A later full hosting campaign needs tenant isolation, secure session handling, documented cost accounting, production persistence, limits against abusive clients, and independently verified remote recovery. Until then use local live mode and static replay.

## ModelVerse 1.0 RC2 Continuation

- Branch `modelverse-rc2` descends directly from qualified RC1 commit `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`v1-rc1` preserved intact).
- All 14 backend/replay guardrails in `tests/test_rc2_guardrails.py` are implemented and passing alongside the 78 RC1 tests (`92 passed, 1 skipped`).
- Worker dispatch ledger (`engineering/rc2-worker-ledger.json`) records all six configured development slots (`nim_1`–`nim_4`, `adaption_1`, `adaption_2`) using strictly numbered keys (no shared `ADAPTION_API_KEY`).
- Showcase artifacts: `blender/` (4.5.18 LTS procedural source + `modelverse_factory.blend`), `web-rc2/` (React 19 + TS + self-hosted OFL fonts + native `esbuild`), `docs/` (GitHub Pages output), `submission/replay/` (offline single-file JS/CSS + relative media).
- Rollback: check out `v1-rc1` (`0c98401a150a8af683a9b1207106ac7fd3cf9d9f`) or restore `.dissentra/backup-*` into a fresh `MODELVERSE_DATA_DIR`. G7 public multi-user live inference remains HOLD.

## ModelVerse 1.0 RC3 Continuation

- Branch `modelverse-rc3` descends directly from qualified RC2 commit `67f5d0eeb09666416128db767fc8173ae22faffc` (`origin/modelverse-rc2` CI run `53118159877` green; `v1-rc1` `0c98401a` untouched).
- Full engineering + creative findings tracking (`F01–F15`, `V01–V12`): [`docs/rc3-findings-ledger.md`](docs/rc3-findings-ledger.md).
- Regression suite: `106 passed, 1 skipped` (`pytest`: 78 RC1 + 14 RC2 guardrails + 14 RC3 audit regressions), `23/23` deterministic Quorum (`10/10` holdout, `0` hard-constraint violations), `9/9` live-local Blackboard 1.1.0 MCP checks, `2/2` live `T25` crash recovery checks, `18/18` WCAG 2.2 AA contrast audit, `6/6` `browser-modelverse.cjs` checks on `127.0.0.1:8765`, `build_static_replay.py --check --mount` pass, `ci_browser_smoke.cjs` pass, `verify_rc3_showcase.cjs` pass (`LCP 1060ms`, `CLS 0.0568`, `0` overflow across 320–1920px + 200% zoom, `consoleErrors: []`, `externalRequests: []`).
- Six-worker RC3 dispatch ledger: `engineering/rc3-worker-ledger.json` (`6/6` succeeded in `35s`, `$0.00685` provider-reported USD, strictly numbered keys).
- Deployment gate: **do NOT** push/merge/switch GitHub Pages until owner approves. Public replay URL stays RC1 (`0c98401a`) until owner switches Pages. **G7** remains **HOLD**.

## ModelVerse 1.0 RC4 Continuation

- Branch `modelverse-rc4` descends directly from `modelverse-rc3` (`af17bd244c160218ec1225319b29f87de4efe4fe`, CI `53137447841` green, Vercel `https://modelverse-rc3.vercel.app/` preserved untouched).
- Findings & release gates: [`docs/rc4-findings-ledger.md`](docs/rc4-findings-ledger.md), [`RELEASE-RC4.md`](RELEASE-RC4.md).
- Key additions: SQLite `generation` CAS + `modelverse_outbox` (`GET /v1/runs/{id}/outbox`), durable metered reservations (`mark_dispatched`/`has_unknown_for_attempt`/`mark_failed_known`), local `#/compare` workflow (`pdfplumber 0.11.11` bounded tables + `bbox` + comparability warnings + explicit `HTTP 422` OCR refusal), deterministic-first `mode="adaptive"` (`0` LLM calls when structured constraints suffice), version-bound public replay exports (`Export v{n} JSON` / `Memo`), 100-case independent Decimal oracle benchmark (`evidence/rc4-benchmark-100.json`, `human_annotated_count=0`), real pitch deck (`ModelVerse-RC4-Pitch.pptx`/`.pdf`), demo videos (`ModelVerse-RC4-Demo-90s.mp4`/`Fallback-30s.mp4`), offline & submission ZIPs, `SHA256SUMS.txt`.
- Verification: `pytest` `114 passed, 1 skipped`, `23/23` Quorum, `9/9` live-local MCP, `2/2` `T25` recovery, `COMPARE_E2E` pass, `verify_rc4_showcase.cjs` `9/9` (`LCP 904ms`, `CLS 0.0493`, `droppedVideoFrames: 0`, `F09/F10 Back+Forward/F14 Tab+Shift+Tab 5 widths/§2.2 exports`), `build_static_replay.py --check --mount`, `OFFLINE_ZIP_MOUNT: PASS`.
- Six-worker RC4 ledger: `engineering/rc4-worker-ledger.json` (`6/6` succeeded in `30.6s`, `$0.00554` provider-reported USD, strictly numbered keys).

## ModelVerse 1.0 RC5 Continuation

- Branch `modelverse-rc5` descends directly from `modelverse-rc4` (`71f807dea6905154de4d9546b6c46e235898872a`, CI `53143493438` green, Vercel `https://modelverse-rc4.vercel.app/` preserved untouched).
- Findings & release report: [`docs/rc5-findings-ledger.md`](docs/rc5-findings-ledger.md), [`RELEASE-RC5.md`](RELEASE-RC5.md).
- Key additions (`E01–E09`): unified `decision_class()` (6 explicit classes), first-class `StructuredRow` reconciliation (`reconcile_structured_rows()`), server-side comparability policies (`audit_comparability()`), complete 9-step adaptive routing receipt, fail-closed Blackboard custody check (HTTP `409` on absent decision record), atomic `save_with_outbox_if_generation()`, `model_family()` / `independence_summary()`, versioned `INTEGRITY_MANIFEST_VERSION = "1.0"` + `GET /v1/runs/{id}/manifest`, indirect prompt-injection test, and 6-case realistic challenge benchmark (`scripts/eval_rc5_challenge.py` → `6/6`, `39` calls avoided, `live_ai_arms: NOT_RUN_HERE`).
- Verification: `pytest` **`123 passed, 1 skipped`**, `23/23` Quorum, `9/9` live-local MCP, `T25` live crash recovery, `build_static_replay.py --check --mount`, `compileall` exit `0`.
- Six-worker RC5 ledger: `engineering/rc5-worker-ledger.json` (**5/6 accepted candidate handoffs** + `adaption_2` honestly recorded as `empty / incomplete` at 3,200 output tokens, `$0.00636` total provider-reported USD across numbered keys).

## ModelVerse 1.0 RC5.1 Continuation

- Branch `modelverse-rc5.1` descends directly from `modelverse-rc5` (`a2b484fc8c2b16b8e7acd8b828fe5ac4f3633116`); commit `bd31ebf1825b0435dd23af5e85d9369ce41af058`.
- **Live public replay:** `https://modelverse-rc51.vercel.app/` (`dpl_BFpDyjPHv1UGKiKUeon6NxLug3NH`, byte-exact SHA-256 parity). Preserved fallbacks: RC4 `https://modelverse-rc4.vercel.app/`, RC3 `https://modelverse-rc3.vercel.app/`, RC1 Pages `https://prathamkapoor.github.io/ModelVerse/`.
- **All 24 audit findings tracked:** [`docs/rc51-findings-ledger.md`](docs/rc51-findings-ledger.md), [`RELEASE-RC51.md`](RELEASE-RC51.md).
- **Verification:** `pytest` **`132 passed, 0 failed, 0 skipped`** (`MODELVERSE_LIVE_MCP=1`), CI `53152407390` **3/3 green** (Ubuntu, Windows, loopback container), `96/96` metamorphic numeric matrix (`numeric_challenge.py`), `23/23` Quorum, `T25` recovery, live 6-case free NVIDIA evaluation (`evidence/rc51-challenge-report.json`), `verify_rc51_showcase.cjs` exit `0` across 6 widths (`320..1920`) + `200%` zoom + WAI-ARIA tablists + `44px` targets.
- **Seven-worker RC5.1 ledger:** `engineering/rc51-worker-ledger.json` (**6/7 succeeded**: `nim_1`–`nim_4`, `adaption_2` DeepSeek `$0.0023514`, W7 Codex Sol Medium; `adaption_1` GLM-5.2 hit output cap `$0.0128212`, recorded honestly).
- **Owner gate (`R-R5-03`):** Root `LICENSE` intentionally not auto-applied; owner must confirm Challenge 02 terms/cutoff and submit the portal entry.

## ModelVerse 1.0 RC5.3 Continuation

- Branch `modelverse-rc5.3` descends directly from `modelverse-rc5.2` (`fd47707834ef30ee723077cffd6da8bb1123c932`, CI `53156668344` 3/3 green).
- **Live public replay unchanged:** `https://modelverse.prathkap.in/` intentionally continues serving qualified RC5.2 (`dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX`) until real `MODELVERSE_RUNTIME_*` credentials qualify live free runtime inference.
- **Release summary & truthful readiness matrix:** [`RELEASE-RC53.md`](RELEASE-RC53.md).
- **Key additions:**
  - Two-plane isolation: `models.toml` (development workers) vs `runtime-models.toml` + `dissentra/runtime_providers.py` (`MODELVERSE_RUNTIME_*` only; 7 routes: `nvidia_1` `z-ai/glm-5.3-flash`, `nvidia_2` `nvidia/nemotron-3.5-super-vl-120b-a12b`, `gemini_free` `gemini-helium` free-tier only/no grounding, `adaption_deepseek` `deepseek-v4.1-flash-1017` authorized metered with separate SQLite spend ledger & zero uncertain auto-retry, `openrouter_glm_free` `z-ai/glm-5.3-20260816:free` GLM replacement only, `cloudflare_gemma` `@cf/google/gemma-4-26b-a4b-it` extraction/verification, `groq_reserve` `openai/gpt-oss-120b` reserve; circuit breaker + family dedup).
  - Setup guide [`docs/rc53-runtime-setup.md`](docs/rc53-runtime-setup.md), registry [`docs/rc53-runtime-registry.json`](docs/rc53-runtime-registry.json), task-based qualifier [`scripts/qualify_runtime_providers.py`](scripts/qualify_runtime_providers.py).
  - Redacted endpoints `GET /v1/runtime/routes` and `GET /v1/runtime/sample`, plus local `#/connections` view table.
  - RC5.2 audit correctness closure (`N01–N09`, `N12`, `N14`, `N15`) and concurrency-safe `test_review_ack_cannot_erase_concurrent_revision_lineage`.
- **Owner actions remaining:** Supply `MODELVERSE_RUNTIME_*` keys for live qualification, choose root `LICENSE`, verify Challenge 02 portal cutoff/fields, and submit. `G7` public multi-user inference remains **HOLD**.
