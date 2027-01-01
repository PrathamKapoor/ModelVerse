# ModelVerse 1.0 RC3 — Findings Ledger (F01–F15 & V01–V12)

Base RC1: `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`v1-rc1`, `main`, `modelverse-v1`)  
Base RC2: `67f5d0eeb09666416128db767fc8173ae22faffc` (`modelverse-rc2`, CI run `53118159877` all green)  
Active RC3 branch: `modelverse-rc3`

## Engineering Audit Findings (F01–F15)

| ID | Sev | Finding | RC3 Fix / Path | Verification | Status |
|---|---|---|---|---|---|
| F01 | P0 | Case-insensitive unit matching (`4 MW` vs `5 mW`) | Exact case-sensitive units + whitelisted `Decimal` SI conversion in `dissentra/quorum.py` | `test_f01_mw_vs_megawatt_and_exact_si_matrix` (`>=384` cross-scale + `>=96` same-unit, `0` false accepts) | FIXED_VERIFIED |
| F02 | P0 | One publication counted twice across DOI formats | Canonical DOI normalizer (`https://doi.org/`, `dx.doi.org/`, `doi:`, bare) in `dissentra/quorum.py` | `test_f02_doi_aliases_unify_and_distinct_stays_separate` | FIXED_VERIFIED |
| F03 | P0 | Uncertain paid calls retried automatically | Per-key attempt inspection & never auto-retry metered failures in `dissentra/runner.py` | `test_f03_metered_failure_never_auto_retries_even_with_free_sibling` + `test_f03_metered_completion_order_permutations_never_retry` | FIXED_VERIFIED |
| F04 | P0 | Concurrent approval loses successor link | Per-run `asyncio.Lock` before `await blackboard.snapshot()` + post-await state re-check in `dissentra/api.py` | `test_f04_concurrent_review_and_revise_preserve_lineage` (real `httpx.AsyncClient` barrier) | FIXED_VERIFIED |
| F05 | P1 | Oversize conflicting measurement discarded | Preserve `out_of_range=True` rows and return `unknown` in `dissentra/quorum.py` | `test_f05_extreme_conflicting_measurement_blocks` | FIXED_VERIFIED |
| F06 | P1 | Candidate case changes materiality handling | Canonical candidate ID lookup in `decide()` (`dissentra/quorum.py`) | `test_f06_claim_candidate_case_keeps_qualified_verdict` (`Delta`/`delta`/`DELTA`) | FIXED_VERIFIED |
| F07 | P1 | Pending review sync requires inference credentials | `persistence_only=True` flag carried across `resume` bypasses provider admission (`dissentra/api.py`, `dissentra/runner.py`) | `test_f07_persistence_only_resume_syncs_without_credentials` | FIXED_VERIFIED |
| F08 | P1 | Published recovery test rejects its own fixture | Aligned `seed()` sources, decision artifact, and `artifact_digests` in `scripts/test_irys_recovery.py` | `python -m scripts.test_irys_recovery` passed 2/2 times + `test_f08` negative control | FIXED_VERIFIED |
| F09 | P1 | Stale version filter hides claims | Atomic `effectiveStatusFilter` + reset on version switch (`web-rc2/src/components/RecordedReplay.tsx`) | Verified in `verify_rc3_showcase.cjs` | FIXED_VERIFIED |
| F10 | P1 | Storyboard routes leave wrong tab | Hash-driven tab state synced with `hashchange`/`popstate` (`RecordedReplay.tsx`) | Verified in `verify_rc3_showcase.cjs` (survives reload) | FIXED_VERIFIED |
| F11 | P1 | Static verification accepts unusable bundles | Hardened `scripts/build_static_replay.py --check --mount` (markers, manifest, media sizes, Chromium mount) | `test_f11_static_replay_checker_rejects_corrupt_bundles` (2 corrupt controls rejected) + `--check --mount` PASS | FIXED_VERIFIED |
| F12 | P1 | Compliance metric repeats answer key | Separated `constraint_compliance` from `expected_candidate` in `scripts/benchmark.py` and added `independent_feasible_selected` in `scripts/quorum_benchmark.py`. Expanded 100-case human-labeled benchmark across 3 domains remains open future work | `test_f12_benchmark_compliance_is_independent_of_expected_candidate` + honest disclosure in `README.md` / `submission/` | PARTIAL_HONEST_DISCLOSURE |
| F13 | P1 | Public Pages omits interactive workspace | Interactive RC3 replay built in `docs/` & `submission/replay/`; live URL stays RC1 until owner authorizes push/Pages switch | Local & offline builds verified; live URL pending owner push | PENDING_OWNER_DEPLOY |
| F14 | P2 | Source drawer loses keyboard focus | Native modal `<dialog>` (`showModal()`) with automatic opener focus restore (`SourceDrawer.tsx`) | Verified in `verify_rc3_showcase.cjs` | FIXED_VERIFIED |
| F15 | P2 | Setup clones wrong default/port | Pinned `git checkout modelverse-rc3`, explicit `127.0.0.1:8765`, updated `scripts/browser-modelverse.cjs` default to `8765` | `browser-modelverse.cjs` 6/6 PASS on `8765` (`evidence/rc3-local-browser/receipt.json`) | FIXED_VERIFIED |

## Creative & Experience Findings (V01–V12)

| ID | Finding | RC3 Correction | Status |
|---|---|---|---|
| V01 | Rounded black video player box in hero | Frameless seamless studio stage cell integrated directly into page plane | FIXED_VERIFIED |
| V02 | Repeating square grid wallpaper | Removed wallpaper gradient; real 12-column CSS Grid structural layout with joined unequal cells | FIXED_VERIFIED |
| V03 | Generic hero pill/sans copy | Editorial `Bricolage Grotesque` headline *"Why did this approval reopen?"* (`212 → 192`, `200 min`) + joined proof strip | FIXED_VERIFIED |
| V04 | Flat rectangular mascot | Plump curved vinyl mascot with brows, dual eye catchlights, stubby arms, rosy cheeks, connected lilac hat nub | FIXED_VERIFIED |
| V05 | Dark industrial striped conveyor | Compact rounded porcelain/lilac toy belt, deep-violet rollers with offset pins, splayed rubber-padded legs | FIXED_VERIFIED |
| V06 | Unsupported entry/exit hover | Supported porcelain feed & exit docks on both sides + anticipation/nod/blink/hop beats (168f–192f @ 24fps) | FIXED_VERIFIED |
| V07 | Hero duplicates Clip A in lower selector | Clip A sits only in Hero; story unfolds B → C → D → E cleanly (4 tabs) | FIXED_VERIFIED |
| V08 | Floor grid clashes with page grid | Removed floor grid; single seamless infinity cyclorama (`BOT_LEFT #E3E3E3`) | FIXED_VERIFIED |
| V09 | Stale dark teal/brown/serif local workspace | Replaced all leftover teal/brown/serif rules with porcelain/lilac/violet/ink (`evidence/rc3-local-browser/`) | FIXED_VERIFIED |
| V10 | Narrow Irys metadata word-fragment wrapping | Stacked uppercase metadata labels in local aside + copyable abbreviated IDs in RC3 replay | FIXED_VERIFIED |
| V11 | Short 5s clips / missing browser telemetry | All 5 HD clips encoded (`864f`, `36.0s @ 24fps`, CRF 18/24, `1,281.4 KB` WebM / `1,782.4 KB` MP4 / `77.5 KB` posters, `0` audio); telemetry green (`LCP 1120ms`, `CLS 0.0568`, `advanced: true`) | FIXED_VERIFIED |
| V12 | Incomplete contrast / skipped live MCP | Ran `verify_rc3_contrast.py` (`18/18 PASS`), `test_blackboard` (`9/9 PASS`), `test_irys_recovery` (`2/2 PASS`), `pytest` (`106 passed, 1 skipped`) | FIXED_VERIFIED |
