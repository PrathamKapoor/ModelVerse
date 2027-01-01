# ModelVerse 1.0 RC5.1 — Portal Draft (Copy-Paste Ready)

**Product name:** ModelVerse  
**Tagline:** *Decisions that stay accountable when evidence changes.*  
**Proposed track:** Challenge 02 — Open-Source Engineering & Building (confirm exact track in participant dashboard)

## Short pitch

AI agents agreeing is not the same as evidence agreeing. ModelVerse turns documents, exact constraints, and optional model deliberation into an inspectable, version-bound decision dossier that teams can challenge, approve, and reopen when stronger evidence arrives — backed by Irys Blackboard custody.

## Problem and users

Engineering and technical procurement teams regularly choose between competing options from mixed-quality vendor quotes, datasheets, and reports. Two trade briefs repeating one bulletin can look like independent corroboration. A persuasive model majority can overlook a hard requirement, lowercase currency conflict, or missing billing period.

## Solution

1. **Deterministic-first intake:** Ingest documents and server-derived `pdfplumber` tables into typed observations bound to exact page/table/row/cell locators and hashes.
2. **Evidence & comparability gates:** Quorum checks exact `Decimal` SI/currency conversions (keeping SI prefixes case-sensitive), deduplicates shared origins (e.g. DOI URLs and bulletin citations), and blocks mixed or unknown material conditions (`tax_basis`, `period`, `test_scope`).
3. **Adaptive routing & independent council:** Resolve clear cases deterministically with **0 LLM calls**. Only escalate on material ambiguity when consent, `>=3` seats, and budget are satisfied. Deduplicate ballots by effective model/family so clones cannot outvote an independent model.
4. **Accountable custody & reopening:** Unify `verified`, `deep`, and `adaptive` routes under a single versioned manifest (`v2.0`) and Irys Blackboard 1.1.0 MCP custody check. When new primary evidence contradicts an approved version, the prior approval remains intact as history and stale approvals fail closed with **HTTP 409**.

## Measured Evidence & Honest Limits

- **Engineering closure (`E-R5-01..14`):** All 7 P0 and 7 P1 independent audit findings closed and regression-tested (`132 passed, 0 failed, 0 skipped` with `MODELVERSE_LIVE_MCP=1`; remote CI run `53152407390` **3/3 green** on Ubuntu, Windows, and loopback container).
- **96-case metamorphic matrix:** Moved from `36/96` (RC5 baseline) to **`96/96`** (`0` false advances, `0` unnecessary abstentions) — synthetic stress matrix, not field accuracy.
- **Live 6-case free NVIDIA evaluation (`evidence/rc51-challenge-report.json`, `$0.00` spent, `human_annotated_count=0`):**
  - `deterministic_quorum`: **6/6 exact**, `0` false advances, `0` calls.
  - `single_live` (`nvidia/nemotron-3-ultra-550b-a55b`): **5/6 exact**, **`1` false advance** (`CH05-RES-DOI-DEDUP` selected `MethodP` despite duplicate DOI root and zero primary evidence), `6` calls.
  - `adaptive_live`: **3/6 exact** (`0` calls / `31–47 ms` on `CH01`, `CH03`, `CH04`), **`0` false advances**, `3` escalated runs stopped honestly at `partial` (`15` calls).
  - `council_live`: **0/6 completed** (`6` stopped honestly at `partial` on free endpoints, `23` calls, `0` false advances).
- **Honest scope:** Public live site is a static read-only replay with zero API keys. Public multi-user live inference remains disabled (`G7 HOLD`). External human annotations are `0`. No fabricated customer traction or ROI claims.

## Go-to-market

Start with technical procurement and engineering reliability teams comparing vendor quotes, hardware specs, and conflicting test reports. Run the local FastAPI loopback workspace with consenting pilot teams to measure review time, shared-origin catches, and conflict-block trust. See [GTM.md](GTM.md).

## Portal Field Checklist

| Field | Value / Action |
|---|---|
| Repository | `https://github.com/PrathamKapoor/ModelVerse` (branch **`modelverse-rc5.1`**, commit **`bd31ebf1825b0435dd23af5e85d9369ce41af058`**) |
| Live Public Replay | **`https://modelverse-rc51.vercel.app/`** (RC4 fallback preserved at `https://modelverse-rc4.vercel.app/`) |
| Offline Replay ZIP | `submission/ModelVerse-RC5.1-Offline-Replay.zip` |
| Walkthrough Video | `submission/ModelVerse-RC5.1-Demo-90s.mp4` (`Fallback-30s.mp4`) |
| Pitch Deck | `submission/ModelVerse-RC5.1-Pitch.pptx` / `ModelVerse-RC5.1-Pitch.pdf` |
| Qualification & Ledger | `RELEASE-RC51.md`, `docs/rc51-findings-ledger.md`, `evidence/rc51-challenge-report.json` |
| **Owner action required** | Confirm official cutoff/terms on `https://hack2skill.com/event/irys_hackathon/dashboard/roadmap`, choose & apply root `LICENSE` if required, and submit final portal entry. |
