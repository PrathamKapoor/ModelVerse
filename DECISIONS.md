# Decisions

- Dissentra lives in a standalone Git repository under the supplied directory. The parent launcher, credentials and other products stay in place.
- Native Codex configuration selects gpt-6.2-sol. The supplied launcher replaces both provider and CODEX_HOME, so external workers use bounded direct calls while the native session owns review and integration.
- Document 03 was absent from the supplied workspace and the named local search. Verify upstream contracts directly and keep attribution evidence. MOSAIC and Hexsembly v1.0 PDFs were located in Downloads and read.
- Clock at initial scan was 2027-01-01 04:22 IST. The public site lists a registration date only. Working estimate is 20 hours from the supplied instruction with a two-hour buffer. Exact portal cutoff and submission requirements remain open.
- NVIDIA developer inference is the no-paid default. Adaption advertises per-token credit charges. Its two specific keys were tested for discovery only pending paid-use authority. Shared Adaption credentials are disabled by default.
- The first vertical slice uses a same-origin browser workspace and supplied corpus to limit install and recovery dependencies. API URL retrieval can be added independently.

- Initial live attempts exposed model arithmetic errors, schema differences and token exhaustion. The release separates issue reporting from mandatory clarification, validates structured outputs, and preserves verbatim evidence and failed attempt receipts. The default demo uses three independent calls across two verified NVIDIA models and discloses the repeated model.
- Added one separately authorized recovery amendment for time and call limits. Frozen original policy, spend and token ceilings survive the amendment.
- The validated six-tool Blackboard server requires an exact upstream Git package revision. The 0.2.4 published npm package exposed the legacy fourteen-tool API and is excluded.
- OmniRoute is optional and tested with an isolated authenticated NVIDIA route. General gateway billing remains unknown and is denied by the strict default.
- The original MOSAIC workflow is adapted to user-reviewed evidence intake and verified scholarly metadata. Full-text web acquisition and generic natural-language hard-constraint grading remain unqualified.

## ModelVerse candidate

- Rename applied in place to GitHub repository ID 1520151808. Base ancestry and local history remain intact.
- The legacy package imports, CLI alias, state directory and internal Irys namespace remain deliberately stable. The public CLI and ASGI module use `modelverse`. Candidate software version is `1.0.0rc1`.
- Public launch is a labelled static replay. The live backend is single-operator and loopback. Shared live hosting has an independent release gate.
- The participant dashboard and exact cutoff remain unverified. Public registration timing was verified, and the previous owner estimate is not treated as the portal deadline.
- Dependency and review findings are documented by actual scope. Metered API USD receipts are separate from local credit reservations, incomplete provider generations cannot checkpoint, and unknown metered outcomes require explicit retry.

## ModelVerse 1.0 RC2 (The Decision Factory)

- Orchestrator transitioned to Gemini 4 Helium High with full Git history preserved from RC1 commit `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`v1-rc1` tag intact).
- Locked art direction superseded prior orange/black RC2 drafts with the porcelain, lilac, violet, and ink Decision Factory palette (`#E2E2E2`, `#F5F5F5`, `#171717`, `#B4B4B4`, `#55555B`, `#DCD0FF`, `#B8A2F0`, `#8E6BD8`, `#7350C2`).
- Windows Smart App Control blocked unsigned DLLs in portable Blender zip and Rollup's native `.node` binary. Rather than disabling OS protections, RC2 uses the official Microsoft Store signed Blender 4.5.18 LTS (`9PM7J9D3G6JQ`) and native ARM64 `esbuild 0.25.12`.
- All 14 RC2 guardrail tests in `tests/test_rc2_guardrails.py` are implemented in `dissentra/api.py` and `dissentra/runner.py` (artifact digest verification on resume, live Blackboard custody & full source/decision integrity check on approve, late-response suppression after cancellation, and integrity-checked live replay captures with 503 fail-closed behavior).
- Public replay (`docs/` and `submission/replay/index.html`) uses React 19 + TypeScript + self-hosted OFL fonts + Blender-rendered silent WebM/MP4/WebP loops, strictly read-only with G7 public multi-user inference kept on HOLD.

## ModelVerse 1.0 RC3 (Independent Audit & Creative Refinement)

- Addressed all 15 independent audit findings (`F01–F15`) and 12 creative findings (`V01–V12`) on branch `modelverse-rc3` branched from `67f5d0e` (CI `53118159877`).
- Enforced exact case-sensitive SI unit matching with whitelisted `Decimal` scale conversion (`F01`), canonical DOI identity normalization (`F02`), per-key metered non-retry across completion orders (`F03`), per-run `asyncio.Lock` + post-await state checks around `review()` and `revise()` (`F04`), preserved out-of-range measurements (`F05`), case-insensitive candidate canonicalization (`F06`), credential-free `persistence_only` resume for `irys_pending` approvals (`F07`), and aligned `test_irys_recovery.py` seeding with negative control (`F08`).
- Replaced repeating wallpaper grid and black hero video frame with a real 12-column CSS Grid editorial layout, frameless `#E2E2E2` hero stage cell, `Bricolage Grotesque` + `Outfit` typography (`SIL OFL 1.1`), headline *"Why did this approval reopen?"*, joined proof metadata strip, story unfolding `B→C→D→E` (zero duplicate Clip A), native modal `<dialog>` (`F14`), hash-synced tabs (`F10`), atomic filter reset (`F09`), and unified porcelain/lilac/violet/ink styling across the local FastAPI workspace (`V09`, `V10`).
- Tightened `.hero-copy-cell` padding and headline scale after live CLS telemetry caught `0.2605` (font swap expanding hero column past the `16:9` video height), lowering CLS to `0.0568`.
- Kept `F12` honest: separated `constraint_compliance` from `expected_candidate` in `scripts/benchmark.py` and added `independent_feasible_selected` in `scripts/quorum_benchmark.py`, while explicitly disclosing that the single recorded comparison chose Bram across all four strategies and an independent 100-case human-labeled benchmark remains open future work.
- Kept `F13` pending owner deployment and **G7** (public multi-user live inference) on **HOLD**.

## ModelVerse 1.0 RC4 (Real Documents, Durable State, Adaptive Routing & Submission Package)

- Branched `modelverse-rc4` from `af17bd244c160218ec1225319b29f87de4efe4fe` while keeping `modelverse-rc3` (Vercel `dpl_9zenAKRUwi5yYBUiEzVUMjwaQF5V`), `modelverse-rc2`, `modelverse-v1`, `main`, and GitHub Pages (`0c98401a`) completely untouched.
- Replaced reliance on in-process `asyncio.Lock` alone with additive SQLite `runs.generation` transactional CAS (`save_if_generation`), `modelverse_outbox`, and durable `modelverse_admissions` states (`reserved`/`dispatched`/`failed_known`/`uncertain`/`settled`).
- Added `pdfplumber 0.11.11` bounded table + bounding-box extraction inside the isolated PDF subprocess (`pypdf 7.4.2` fallback), `StructuredRow` schema, and the local `#/compare` workflow with comparability warnings (`tax_basis`, `period`, `test_scope`, `currency`) and explicit `HTTP 422` OCR refusal.
- Uninstalled `hypothesis 6.179.0` because Windows ARM64 Smart App Control blocked its unsigned `_native` DLL; replaced with deterministic seeded pure-Python property tests (`250` SI boundary + `50` DOI alias invariants).
- Added deterministic-first `mode="adaptive"` (`0` LLM calls when structured constraints suffice or `consent=false`, recording `routing_trace`), version-bound public replay exports, frozen 100-case independent Decimal oracle benchmark (`human_annotated_count=0`), real PPTX/PDF pitch deck, Playwright walkthrough MP4s, offline & submission ZIPs, and `SHA256SUMS.txt`.

## ModelVerse 1.0 RC5 (Engineering Hardening & Decision Intelligence)

- Branched `modelverse-rc5` from `71f807d` while keeping RC4 (`https://modelverse-rc4.vercel.app/`), RC3 (`https://modelverse-rc3.vercel.app/`), RC2, RC1, and GitHub Pages (`0c98401a`) completely untouched.
- Unified decision integrity (`E01`) with 6 explicit `decision_class()` values, made `StructuredRow` first-class in Quorum without letting operator edits masquerade as independent primary proof (`E02`), enforced server-side comparability (`currency`, `tax_basis`, `period`, `quantity_basis`, `test_scope`, `test_conditions`) (`E03`), recorded the 9-step adaptive routing receipt (`E04`), made Blackboard custody fail closed when the decision record is absent (`E05`), unified run-state CAS and durable outbox commits inside one SQLite transaction (`E06`), tracked `model_family()` independence (`E08`), and versioned `INTEGRITY_MANIFEST_VERSION = "1.0"` with adversarial negative controls (`E09`).
- Kept comparative evaluation honest: `eval_rc5_challenge.py` reports deterministic rules (`6/6`, `39` calls avoided) and explicitly discloses `live_ai_arms: NOT_RUN_HERE` (zero constant-Alpha fake AI baseline).
- Recorded `adaption_2` (`deepseek-v4.1-flash-1017`) `w2-concurrency-outbox` honestly as `empty / incomplete` (3,200 output cap reached on reasoning) rather than fabricating 6/6 acceptance or retrying blindly.

## ModelVerse 1.0 RC5.1 (Audit Closure, Editorial Laboratory UI & Live Comparative Benchmark)

- Branched `modelverse-rc5.1` from `a2b484fc8c2b16b8e7acd8b828fe5ac4f3633116` after verifying all `35/35` checksums in `ModelVerse-RC5-Combined-Audit-and-UI-Kit.zip` and reproducing every baseline defect locally.
- Unified custody across `verified`, `deep`, and `adaptive` via explicit `custody_policy` (`"required"` by default; explicit `"offline_advisory"` opt-out), enforcing nested Blackboard `content.digest` recomputation on approval (`HTTP 409` on absent/duplicate/disputed/mismatched records).
- Kept primary hard-fails as `"fail"` when a secondary report contradicts them so secondary reports can never rescue an excluded candidate, while downgrading passing primaries to `"unknown"` when contradicted by a report or scientific/lowercase-currency measurement.
- Fixed `manifest v2.0` to bind full request constraints, structured rows, exact passage sets, and ALL artifacts (including optional `openings`/`reviews`/`revisions`), and added atomic SQLite outbox ack + run CAS (`ack_outbox_and_save_if_generation`).
- Preserved the RC3/RC4 hero and 5 Blender clips verbatim while rebuilding below the fold into the Editorial Laboratory (`EvidenceOriginGraph`, `ThresholdRuler`, 3-column `CouncilDebateTable`, dark `#24212E` `IrysArchiveLineage`, WAI-ARIA roving `tabIndex` + `Arrow`/`Home`/`End`, `44px` touch targets).
- Deployed `docs/` (excluding markdown ledgers) to a new separate Vercel project `hex-sembly/modelverse-rc51` (`https://modelverse-rc51.vercel.app/`, `dpl_BFpDyjPHv1UGKiKUeon6NxLug3NH`), preserving RC4, RC3, Pages, and `main`. Left root `LICENSE` choice and final portal submission to the owner (`R-R5-03`).

## ModelVerse 1.0 RC5.2 & RC5.3

- **RC5.2 (`fd47707`):** Preserved hero and all 8 frozen backend modules verbatim while adding the sculptural 6-station `DecisionFactoryStage` + animated `ProofBridge` and promoting single staged deployment `dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX` to `https://modelverse.prathkap.in/` inside the existing `hex-sembly/modelverse-rc51` project (zero extra Vercel projects).
- **RC5.3 (`modelverse-rc5.3`):** Separated development credentials (`models.toml`) from product runtime credentials (`runtime-models.toml` + `dissentra/runtime_providers.py`, `MODELVERSE_RUNTIME_*` only). Configured the 7-route runtime pool (`nvidia_1` GLM 5.3 Flash, `nvidia_2` Nemotron 3.5 Super VL, `gemini_free` free-tier only/no paid grounding, `openrouter_glm_free` `:free` GLM replacement with `allow_fallbacks: false`, `adaption_deepseek` authorized metered runtime with separate `modelverse_runtime_spend` caps & zero uncertain auto-retry, `cloudflare_gemma` extraction/verification, `groq_reserve` low-priority reserve). Closed independent RC5.2 audit findings `N01–N09`, `N12`, `N14`, `N15`. Kept `https://modelverse.prathkap.in/` on RC5.2 until real `MODELVERSE_RUNTIME_*` keys qualify live inference; `httpx.MockTransport` tests are reported strictly as simulated.
