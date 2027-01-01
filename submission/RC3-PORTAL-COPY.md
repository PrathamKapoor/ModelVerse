# ModelVerse 1.0 RC3 — Submission Copy & 5-Slide Pitch Outline

## Short Pitch
**An approved decision can expire when evidence changes. ModelVerse shows the exact passage that changed it and preserves the prior review.**

ModelVerse helps a lab coordinator or engineering lead compare vendor quotes and test reports without counting duplicated marketing claims as separate proof or missing a contradictory report after a decision was approved. Public visitors can inspect a read-only recorded synthetic investigation with zero API keys; local users run the full FastAPI + SQLite + Irys Blackboard workspace on loopback.

## Extended Summary
- **Problem:** Multi-agent agreement can echo a single republished source, and prior approvals often become silent liabilities when new primary test reports arrive.
- **Solution:** Independent council openings, anonymized peer objections, deterministic Quorum checks (exact case-sensitive SI units with `Decimal` scaling, canonical DOI origin deduplication, out-of-range conflict preservation), version-bound human review, and Irys Blackboard custody with reopening reconciliation.
- **Honest Evidence Scope:** In the recorded synthetic procurement case, all four strategies selected Bram (`212 jobs/hr`, `$1,120`). Later primary replication (`S4`, `192 jobs/hr` vs `200` floor) reopened the decision into `v2 Blocked` while keeping `v1` approval intact (`HTTP 409` on stale approvals). Offline deterministic suite: `23/23` (`10/10` holdout). Expanded RC3 audit regressions: `106 passed, 1 skipped` (pytest), `9/9` live-local MCP checks, `2/2` live crash recovery checks (`T25`).
- **Safety / Deployment Boundary:** Public replay is read-only and credential-free. Public multi-user live inference (**G7**) remains **HOLD**.

## 5-Slide Pitch Deck Outline
1. **The Problem:** College lab coordinator comparing vendor quotes and lab reports — duplicated claims and stale approvals.
2. **The Decisive Conflict:** Bram approved at `212 jobs/hr` (`200 min`) → `S4` reports `192 jobs/hr` (`v1` preserved, `v2` blocked).
3. **Architecture & Irys Custody:** Brief → Isolated Council → Quorum exact units & DOI dedup → Irys Blackboard 1.1.0 immutable packets + crash recovery.
4. **Honest Evaluation:** Single recorded case (all 4 modes chose Bram), `23/23` deterministic suite, `15` independent audit findings addressed (`F12` 100-case human-labeled benchmark & `F13` live Pages switch noted transparently).
5. **Adoption Path:** Campus procurement pilot measuring review time, duplicate-source catches, corrected fields, and missed post-approval changes (no invented ROI).
