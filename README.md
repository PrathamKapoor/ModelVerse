# ModelVerse

### *Decisions that stay accountable when evidence changes.*

> **RC5.2 Live Demo:** **[https://modelverse.prathkap.in/](https://modelverse.prathkap.in/)** (permanent custom domain on `hex-sembly/modelverse-rc51`) · Branch `modelverse-rc5.2`. See [RELEASE-RC52.md](RELEASE-RC52.md) for the collectible toy Decision Factory overhaul, frozen RC5.1 engine (`132/132` pytest, `96/96` numeric stress matrix), and live 6-case evaluation ([`evidence/rc51-challenge-report.json`](evidence/rc51-challenge-report.json)). RC4 (`https://modelverse-rc4.vercel.app/`), RC3, and RC1 GitHub Pages remain preserved untouched.

ModelVerse is a local research and decision workspace. It lets a council of models review the same evidence independently, challenge one another, and produce a dossier whose claims, source lineage, and constraints can be checked before a human acts.

---

## Why ModelVerse?

Three agents can agree while citing three copies of the same report. ModelVerse shows how many agents agreed, which passages they cited, and where those passages came from. If a recommendation misses a hard requirement, the measured result governs the decision.

## The Product Loop

```text
Brief + sources → Independent council → Anonymous objections
       → Evidence and constraint checks → Human review → Irys Blackboard
```

1. **Frame** the question, allowed corpus, candidates and hard limits.
2. **Deliberate** in separate model contexts, then review anonymized positions and record revisions.
3. **Verify** exact quotes, source origins, conflicting measurements and hard requirements.
4. **Decide** whether to recommend a candidate, qualify the result or abstain.
5. **Review and reopen** versioned decisions with real Blackboard records and exports.

## Screenshot Gallery

### RC5.2 Showcase — The Collectible Toy Decision Factory (Desktop 1440px & Mobile 390px)

![ModelVerse 1.0 RC5.2 frozen hero and Conveyor of Proof bridge](evidence/rc52-browser/rc52-hero-bridge-1440.png)

![ModelVerse 1.0 RC5.2 Station 02 Trace — shared OmniScale origin merge](evidence/rc52-browser/rc52-ch1-trace.png)

![ModelVerse 1.0 RC5.2 Station 04 Deliberate — 3 council mascot tokens across 2 families](evidence/rc52-browser/rc52-ch3-deliberate.png)

![ModelVerse 1.0 RC5.2 Station 06 Reopen — v1 preserved vs v2 blocked](evidence/rc52-browser/rc52-ch5-reopen.png)

![ModelVerse 1.0 RC5.2 mobile layout at 390px](evidence/rc52-browser/rc52-mobile-390.png)

### Local FastAPI Workspace — Unified Theme (Desktop)

![ModelVerse local FastAPI workspace styled in the unified porcelain, lilac, violet, and ink theme](evidence/rc3-local-browser/research-studio.png)

### Local Decision Dossier (Historical RC1)

![ModelVerse decision dossier showing the selected and excluded options](evidence/modelverse-browser/replay-decision.png)

## Core Capabilities

| Capability | What you can inspect |
| --- | --- |
| MOSAIC research | Frozen brief, supplied sources, research questions and validation experiments |
| Council | Isolated openings, anonymous peer objections, revisions and dissent |
| Quorum | Quote integrity, model-assisted semantic support, shared origins and deterministic constraint checks |
| Irys Blackboard | Versioned records, links, challenges, persistent packets and exports |
| Recovery | Checkpoints, cancellation, a bounded retry amendment and version-specific review |
| Evaluation | Single model, majority vote, council and verified council on the same labelled case |

## System Architecture

```mermaid
flowchart LR
    UI[Browser workspace] --> API[FastAPI]
    API --> DB[(SQLite and local corpus)]
    API --> Run[Run coordinator]
    Run --> Model[Direct provider or OmniRoute]
    Run --> Q[Quorum evidence gate]
    Q --> BB[Irys Blackboard MCP]
    API --> Crossref[Opt-in Crossref discovery]
```

Python 3.12 and FastAPI serve the API and browser interface from one process. SQLite stores investigations and checkpoints. The pinned Blackboard server runs as a local Node.js subprocess. Playwright covers the browser workflow.

## Quickstart

ModelVerse provides four distinct paths — pick the one you need:

- **Public RC4 replay (live, read-only, zero keys):** [https://modelverse-rc4.vercel.app/](https://modelverse-rc4.vercel.app/) *(separate Vercel project; RC3 fallback preserved at [https://modelverse-rc3.vercel.app/](https://modelverse-rc3.vercel.app/))*
- **Historical RC1 Pages fallback (read-only, zero keys):** [https://prathamkapoor.github.io/ModelVerse/](https://prathamkapoor.github.io/ModelVerse/) *(RC1 `0c98401a`, preserved untouched)*
- **Offline single-file replay (zero network/keys):** open [`submission/replay/index.html`](submission/replay/index.html) directly in a browser.
- **Local interactive workspace (FastAPI + SQLite + Irys Blackboard):** follow steps 1–3 below (`http://127.0.0.1:8765`).
- **Showcase & 3D animation rebuild (developers):** see step 4 below.

### 1. Clone and install (pinned RC4 revision)

Install Python 3.12, Node.js 18 or later, and Git. The recorded setup used Windows 11 ARM64 and Node.js 24.

```powershell
git clone https://github.com/PrathamKapoor/ModelVerse.git
cd ModelVerse
git checkout modelverse-rc5.3
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe scripts\install_blackboard.py
```

### 2. Configure models

```powershell
Copy-Item .env.example .env
```

Get an API key from [NVIDIA Build](https://build.nvidia.com/) and set `NVIDIA_API_KEY` locally for the default demo. `NIM_2_API_KEY` and `NIM_3_API_KEY` override that key for their respective slots. You can open the workspace without credentials. Model execution requires a configured route and explicit consent to send the corpus.

Optional Adaption routes use `ADAPTION_1_API_KEY` for GLM-5.2 and `ADAPTION_2_API_KEY` for DeepSeek. Their credit-priced calls require `MODELVERSE_ENABLE_METERED=true` and explicit authorization with a positive credit ceiling. The shared Adaption key is opt-in. Account and global credit reservations apply per local UTC day. Provider balances remain unknown when unavailable. For the optional gateway, see the [OmniRoute evidence and reproducible probe](evidence/omniroute.json).

### 3. Start the workspace

```powershell
.\.venv\Scripts\python.exe -m modelverse
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The same service serves the browser and API. The previous `.dissentra/data` path and `DISSENTRA_DATA_DIR` remain supported. `MODELVERSE_DATA_DIR` explicitly selects a different directory. The legacy CLI and Python imports still work.

Select **Explore recorded case** for a read-only view of the captured synthetic investigation and subsequent reopening. Replay requires no API key. [Open the public static replay](https://prathamkapoor.github.io/ModelVerse/) or use the [offline copy](submission/replay/index.html).

### 4. Rebuild the RC3 showcase & 3D animations

```powershell
# Rebuild React 19 + TypeScript showcase from validated captures (uses native esbuild)
.\.venv\Scripts\python.exe scripts\build_static_replay.py
.\.venv\Scripts\python.exe scripts\build_static_replay.py --check --mount

# Re-render Blender 4.5.18 LTS animations (resumable 50-frame PNG chunks) & encode silent WebM/MP4/WebP
blender-launcher.exe --background --factory-startup --python-exit-code 1 --python blender/render_pipeline.py -- --mode render --clip intake --quality desktop --max-frames 50
.\.venv\Scripts\python.exe blender\encode_media.py --clip all
```

All 3D assets are original procedural Blender scripts under `blender/`. Design rationale and asset provenance live in [docs/design-reference.md](docs/design-reference.md). Independent audit tracking (F01–F15 & V01–V12) lives in [docs/rc3-findings-ledger.md](docs/rc3-findings-ledger.md). Public replay media is silent (zero audio streams) and lazy-loaded with `prefers-reduced-motion` and offscreen pause support.

## Demo Flow

1. Select **New investigation** and **Load demo dossier**. The procurement case is synthetic.
2. Inspect the corpus and the budget, then authorize inference and start the verified council. The default uses three independent seats across two model families.
3. In **Evidence**, compare the reports that cite the same bulletin with the independent lab measurements.
4. In **Decision**, inspect Bram's 1,120 USD cost and 212 jobs/hour throughput, the excluded candidates and the uncertainty that remains.
5. Record a version-specific advisory review, download a dossier or Blackboard report, and reopen the run after restarting the service.

The [candidate dossier](evidence/candidate-procurement.json) and [revision proof](evidence/modelverse-live/living-decision.json) capture the real workflow. A [public-source architecture dossier](evidence/public-database-dossier.json) captures an abstention.

## Verification & Testing

```powershell
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m pytest -q --basetemp .dissentra\pytest-run tests
.\.venv\Scripts\python.exe -m scripts.test_blackboard
.\.venv\Scripts\python.exe -m scripts.test_irys_recovery
npm ci
npx playwright install chromium
$env:MODELVERSE_BROWSER_INGESTION = '1'
node scripts/browser-modelverse.cjs
```

The browser assets are served directly and require no frontend build. The [current test ledger](TEST-RESULTS.json) and [RC3 findings ledger](docs/rc3-findings-ledger.md) separate deterministic checks from real provider, browser and Irys evidence. The [live benchmark](evidence/modelverse-live/comparison.json) covers one synthetic case where all four strategies selected Bram (a simple rules baseline also selects Bram). Expanded 100-case independent human-labeled evaluation (**F12**) remains open future work; public multi-user live inference (**G7**) remains on HOLD. `scripts/browser-modelverse.cjs` defaults to `http://127.0.0.1:8765` (matching `python -m modelverse`).

## Documentation

| Document | What it covers |
| --- | --- |
| [Architecture and recovery](FLOW.md) | Pipeline, persistence and checkpoints |
| [Release qualification](RELEASE.md) | Live evidence and release boundaries |
| [Verification evidence](TEST-RESULTS.json) | Commands, results and test scope |
| [Security](SECURITY.md) | Local trust boundaries and advisories |
| [Third-party notices](THIRD_PARTY.md) | Upstream dependencies, licenses and references |
| [Engineering handoff](HANDOFF.md) | Implementation ownership and continuation |

## Known Limitations

- The server targets a single local operator on loopback.
- Crossref discovery returns bibliographic metadata. Add pasted text, local text/Markdown files, two vetted plain-text RFC URLs with consent, or text-layer PDFs up to 1 MiB and 20 pages. PDF evidence uses page-qualified locators. Scanned or encrypted PDFs require a usable text excerpt.
- Hard numeric limits use exact primary lines such as `Bram total cost: 1120 USD`. Semantic review is model-assisted and can abstain.
- The comparison covers one synthetic case. AO, Promptfoo, arbitrary URL retrieval, OCR, and a hosted multi-user inference service are outside the qualified scope.


## Backup and rollback

Stop the local server that owns the data directory before backing up. The command creates a verified snapshot in a new directory. Restore always targets a new directory, so rollback is selecting your previous data directory again rather than overwriting it.

```powershell
.\.venv\Scripts\python.exe -m modelverse.state backup .dissentra\data .dissentra/backup-1
.\.venv\Scripts\python.exe -m modelverse.state restore .dissentra/backup-1 .dissentra/restored-data
$env:MODELVERSE_DATA_DIR = (Resolve-Path .dissentra/restored-data).Path
.\.venv\Scripts\python.exe -m modelverse
```

Keep state snapshots private. For the verified deployment boundary and container instructions, see the [submission kit](submission/README.md).
