# ModelVerse 1.0 RC5.1 — Release Summary

**Product Promise:** *Decisions that stay accountable when evidence changes.*

## Highlights (from `a2b484f` → `modelverse-rc5.1`)
- **All 7 P0 engineering defects closed (`E-R5-01..07`):**
  - Unified custody policy across `verified`, `deep`, and `adaptive` routes (`custody_policy="required"`, explicit `offline_advisory` opt-out only).
  - Real local Irys Blackboard 1.1.0 MCP verification rejects disputed/reopened decisions (HTTP `409`) and parses/recomputes nested `content.digest`.
  - Server-derived `pdfplumber` PDF tables establish hard constraints (`A pass 80 / B fail 200`, `selected="A"`).
  - Fresh 96-case metamorphic matrix improved from **`36/96` → `96/96`** (`0` false advances, `0` unnecessary abstentions).
  - Integrity Manifest `v2.0` binds request constraints, structured rows, exact passage sets, and ALL artifacts (including `openings`, `reviews`, `revisions`).
  - Strict `StructuredRow` provenance validation quarantines forged sources, invalid locators, duplicate `row_id`s, and malformed values without blocking valid primary evidence.
- **All 7 P1 engineering findings closed (`E-R5-08..14`):**
  - Comparability blocks `unknown_vs_annual` and mixed billing-period prose.
  - Effective model/family ballot deduplication prevents duplicate seats from outvoting an independent family (`A,A,B` → `1–1` tie abstains).
  - Atomic SQLite outbox ack + run-state CAS (`ack_outbox_and_save_if_generation`) + `op_id` payload collision rejection.
  - Pre-dispatch adaptive escalation gate blocks under-provisioned 1-seat requests with `0` invocations (`adaptive_insufficient_seats`).
  - Lifecycle-first `decision_class()` truth table never labels queued/running/failed/cancelled runs `verified`.
  - Live 6-case comparative runner (`scripts/eval_rc51_challenge.py --live-consent --case-limit 6`) implemented and executed against real free NVIDIA routes (`evidence/rc51-challenge-report.json`).
  - Pinned optional docs deps (`requirements-docs.txt`) wired into `.github/workflows/qualification.yml`; version strings updated to `1.0.0rc5.1`.
- **Editorial Laboratory UI Overhaul (`U-R5-01..06`):**
  - Preserves exact RC3/RC4 hero (`Why did this approval reopen?`) & 5 silent HD Blender 4.5.18 LTS animations.
  - Adds interactive `EvidenceOriginGraph` (SVG + List toggle), `ThresholdRuler` (`212 → 192` vs `200` floor, explicit unresolved/approval blocked), compact 3-column `CouncilDebateTable`, and dark `#24212E` `IrysArchiveLineage` parent→child SVG.
  - Full WAI-ARIA tablist keyboard navigation (`Arrow`/`Home`/`End` + roving `tabIndex`), `44px` touch targets, `0` console errors, `0` external requests, `200%` zoom & 6-width Chromium QA.
- **Preserved Fallbacks:**
  - RC4 Vercel: `https://modelverse-rc4.vercel.app/` (untouched)
  - RC3 Vercel: `https://modelverse-rc3.vercel.app/` (untouched)
  - RC1 GitHub Pages: `https://prathamkapoor.github.io/ModelVerse/` (untouched)
- **Live 6-case comparative evaluation (`evidence/rc51-challenge-report.json`, 24 rows, free NVIDIA routes, `$0.00` spent):**
  - `deterministic_quorum`: **6/6 exact**, `0` false advances, `0` calls.
  - `single_live` (`nim_2` / `nemotron-3-ultra-550b-a55b`): **5/6 exact**, **`1` false advance** (`CH05-RES-DOI-DEDUP` selected `MethodP` despite duplicate DOI root & zero primary proof), `6` calls.
  - `adaptive_live`: **3/6 exact** (`0` calls / `31–47 ms` on `CH01`, `CH03`, `CH04`), **`0` false advances**, `3` escalated runs stopped honestly at `partial` (`15` calls total).
  - `council_live`: **0/6 completed** (`6` stopped honestly at `partial` / opening threshold on free endpoints, `23` calls, `0` false advances).
- **Worker Ledger (`engineering/rc51-worker-ledger.json`):** 7/7 dispatched (6/7 succeeded: `nim_1`–`nim_4`, `adaption_2` DeepSeek `$0.0023514`, W7 Codex Sol Medium; `adaption_1` GLM-5.2 hit output cap `$0.0128212`, recorded honestly).
- **Owner Decisions Still Required (`R-R5-03`):**
  - Choose and add a root `LICENSE` if required by Challenge 02 terms (not auto-applied).
  - Confirm official portal deadline/fields and submit the final hackathon entry.
  - Public multi-user live inference remains disabled (`G7 HOLD`).
