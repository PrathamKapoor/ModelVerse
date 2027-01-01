# ModelVerse 1.0 RC4 — Release Gate Report (`G0–G10`)

| Gate | Status | Evidence & Scope |
|---|---|---|
| G0 Portal | UNVERIFIED | Participant dashboard cutoff/fields not accessed from this session; portal **NOT submitted**. |
| G1 Engine | GO | `F01–F07` + 14 RC2 guardrails + 250 seeded property invariants + SQL CAS (`save_if_generation`) + durable metered reservations (`modelverse_admissions`). |
| G2 Persistence / Irys | GO (local) | `9/9` live-local Blackboard 1.1.0 MCP checks, `2/2` live `T25` crash recovery checks, `modelverse_outbox` + `GET /v1/runs/{id}/outbox`. Local stdio receipt (not on-chain finality). |
| G3 Document product | GO (digital PDFs) / PARTIAL (OCR & PDF.js) | Local `#/compare` workflow, `pypdf 7.4.2` + `pdfplumber 0.11.11` table/`bbox` extraction, editable rows, comparability warnings, explicit `HTTP 422` OCR refusal. No `PDF.js` canvas viewer or local OCR runtime. |
| G4 Adaptive intelligence | GO | `mode="adaptive"` runs `0` LLM calls when structured inputs suffice or `consent=false`; never lets model majority override hard constraints; records `routing_trace`. |
| G5 Comparative evaluation | PARTIAL | Frozen 100-case independent Decimal oracle across 3 domains (`evidence/rc4-benchmark-100.json`): Quorum `100/100` vs simulated plurality `33/100` (`47` false approvals). **`human_annotated_count=0`**; full 100×6 live paid LLM sweep intentionally NOT run. |
| G6 Submission materials | GO | `ModelVerse-RC4-Pitch.pptx`, `ModelVerse-RC4-Pitch.pdf`, `ModelVerse-RC4-Demo-90s.mp4`, `ModelVerse-RC4-Fallback-30s.mp4`, `ModelVerse-RC4-Offline-Replay.zip`, `ModelVerse-RC4-Submission-Kit.zip`, `SHA256SUMS.txt`. |
| G7 Public multi-user live inference | HOLD | Deliberately out of scope. Public replay is strictly static, read-only, and credential-free. |
| G8 Creative, UX & accessibility | GO | Frameless porcelain/lilac/violet/ink UI, 5 HD silent 720p24 Blender clips (retained from RC3), `F09/F10/F14` verified across click/Back/Forward/reload and 5 widths Tab/Shift+Tab/Escape, manual contrast `18/18`. |
| G9 CI & reproducibility | PENDING_PUSH | Local verification running/complete; remote CI on `origin/modelverse-rc4` to run after final RC4 commit & push. |
| G10 Public static release | GO | Separate Vercel Hobby project `hex-sembly/modelverse-rc4`: **`https://modelverse-rc4.vercel.app`** (`dpl_J3PYQknrohkYdcwWCeVjcWVyX4jC`, immutable `https://modelverse-rc4-i44egb2vp-hex-sembly.vercel.app`), anonymous HTTP `200`, `index.html` SHA-256 `614eca69...` matches local build. `modelverse-rc3` and GitHub Pages (`0c98401a`) untouched. |

### Preserved Baselines (Untouched)
- `main` / `modelverse-v1` (RC1): `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`https://prathamkapoor.github.io/ModelVerse/`)
- `modelverse-rc2`: `67f5d0eeb09666416128db767fc8173ae22faffc` (CI `53118159877`)
- `modelverse-rc3`: `af17bd244c160218ec1225319b29f87de4efe4fe` (CI `53137447841`, Vercel `https://modelverse-rc3.vercel.app/`)
