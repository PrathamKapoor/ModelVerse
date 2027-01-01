# ModelVerse 1.0 RC5 — Release Qualification Report

- **Branch:** `modelverse-rc5` (descendant of RC4 `71f807dea6905154de4d9546b6c46e235898872a`)
- **Preserved Fallbacks (UNTOUCHED):**
  - RC4 Vercel: `https://modelverse-rc4.vercel.app/` (`dpl_J3PYQknrohkYdcwWCeVjcWVyX4jC`)
  - RC3 Vercel: `https://modelverse-rc3.vercel.app/` (`dpl_9zenAKRUwi5yYBUiEzVUMjwaQF5V`)
  - RC1 GitHub Pages: `https://prathamkapoor.github.io/ModelVerse/` (`0c98401a`)

## Verification Summary
- **`pytest` (full suite RC1–RC5):** `123 passed, 1 skipped in 16.96s`
- **Deterministic Quorum:** `23/23` (`10/10` holdout, `0` hard-constraint violations)
- **RC5 6-Case Realistic Challenge Suite (`evidence/rc5-challenge-report.json`):** `6/6` exact, `0` false approvals, `0` false rejections, `4/4` correct abstentions, `39` model calls avoided (deterministic rules only; live AI arms explicitly disclosed as not re-run in this offline script).
- **Retained 100-Case Decimal Oracle (`evidence/rc4-benchmark-100.json`):** `100/100` Quorum (`human_annotated_count=0`).
- **Live Local Irys Blackboard 1.1.0 MCP:** `9/9` checks passed; `test_irys_recovery.py` passed (`T25`).
- **Static Replay & Visual Identity:** Preserved RC4 porcelain/lilac/violet/ink UI and all 5 Blender 720p24 HD clips untouched; `build_static_replay.py --check --mount` verified.
- **Public Multi-User Live Inference (`G7`):** **HOLD** (intentionally disabled).
- **Portal Submission (`G0`):** **NOT submitted** without explicit owner approval.
