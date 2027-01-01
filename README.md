# ModelVerse

### *Decisions that stay accountable when evidence changes.*

> **RC5.3 Live Demo:** [modelverse.prathkap.in](https://modelverse.prathkap.in/) · [Release notes](RELEASE-RC53.md) · [Runtime model catalog](runtime-models.toml) · Irys Prove & Build — Challenge 02.

ModelVerse is a multi-model decision assurance workspace. It lets a council of AI models review the same evidence independently, challenge one another, and produce a dossier whose claims, source lineage, and constraints can be checked before a human acts. When material evidence changes, an approved decision can be reopened while preserving its original review and Irys Blackboard history.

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

## AI Models Used in ModelVerse

These are the **product inference models**, not the coding assistants used to develop the application. The public live demo sends curated evidence to real model APIs, displays their responses, and checks the outcome using ModelVerse's deterministic constraint engine.

| Model | Provider | Role in the product | Demonstration evidence |
| --- | --- | --- | --- |
| **NVIDIA Nemotron 3.5 Super VL 120B A12B** | NVIDIA NIM | Independent council and source extraction | Successful live council and extraction |
| **Gemini Helium** (`gemini-helium`) | Google Gemini API | Independent evidence and constraint review | Successful live response in captured council run; intermittent timeouts also observed |
| **GPT-OSS 120B** | Groq | Reserve council member | Successful live currency-conflict review |
| **Gemma 4 26B A4B IT** | Cloudflare Workers AI | Evidence extraction and verification | Successful live extraction of 212 jobs/hour with exact source quotation |
| **Inkling 2 Small** | NVIDIA NIM | Primary independent council member | Configured in RC5.3.3, replacing the previous GLM Flash route |
| **Particle 1** (`particle-ai/particle-1:free`) | OpenRouter | Independent council member, classified as DeepSeek family by the runtime | Configured in RC5.3.3, replacing the previous OpenRouter GLM route |

**Local-only optional runtime:** DeepSeek V4.1 Flash 1017 via Adaption passed local task qualification. It is metered and explicitly disabled on the public endpoint. It does not add a second independent family vote alongside Particle 1.

The earlier captured currency-conflict demonstration returned three distinct successful council families (Gemini, GPT-OSS and Nemotron). The deterministic decision was **BLOCKED** because the sources used incompatible currencies without an exchange rate. The source extraction demonstration returned a verbatim measurement of **212 jobs/hour**.

Route configuration and historical results: [Runtime catalog](runtime-models.toml) · [Live council receipt](evidence/rc53-deployed-council.json) · [Live extraction receipt](evidence/rc53-deployed-extraction.json) · [Release qualification](RELEASE-RC53.md). The stored council receipt predates the final route replacements; configuration alone does not establish successful inference. Free routes have no paid fallback configured, and availability is subject to provider entitlement and rate limits.

> The public live inference demo is **advisory only**. The recorded Irys replay and local workbench demonstrate versioned approvals and actual Blackboard custody. A successful model quorum is not an approval.

## Screenshot Gallery

### Public website and Decision Factory

![ModelVerse hero and Conveyor of Proof](evidence/rc52-browser/rc52-hero-bridge-1440.png)

| Trace evidence origins | Independent council |
| :---: | :---: |
| ![Shared evidence origin merge](evidence/rc52-browser/rc52-ch1-trace.png) | ![Independent deliberation](evidence/rc52-browser/rc52-ch3-deliberate.png) |

| Reopen a decision | Mobile experience |
| :---: | :---: |
| ![Previous approval preserved and new revision blocked](evidence/rc52-browser/rc52-ch5-reopen.png) | <img src="evidence/rc52-browser/rc52-mobile-390.png" alt="ModelVerse mobile layout" width="260"> |

### Local decision workspace

| Research studio | Decision dossier |
| :---: | :---: |
| ![Local research workspace](evidence/rc3-local-browser/research-studio.png) | ![Historical RC1 dossier](evidence/modelverse-browser/replay-decision.png) |

The showcase screenshots are from RC5.2, whose visual assets are retained in RC5.3. The local captures illustrate the separate full workbench.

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

ModelVerse provides several ways to explore the project:

- **Current public demo (RC5.3, no user API keys required):** [https://modelverse.prathkap.in/](https://modelverse.prathkap.in/) — curated live inference and recorded Irys replay.
- **Public RC4 replay (live, read-only, zero keys):** [https://modelverse-rc4.vercel.app/](https://modelverse-rc4.vercel.app/) *(separate Vercel project; RC3 fallback preserved at [https://modelverse-rc3.vercel.app/](https://modelverse-rc3.vercel.app/))*
- **Historical RC1 Pages fallback (read-only, zero keys):** [https://prathamkapoor.github.io/ModelVerse/](https://prathamkapoor.github.io/ModelVerse/) *(RC1 `0c98401a`, preserved untouched)*
- **Offline single-file replay (zero network/keys):** open [`submission/replay/index.html`](submission/replay/index.html) directly in a browser.
- **Local interactive workspace (FastAPI + SQLite + Irys Blackboard):** follow steps 1–3 below (`http://127.0.0.1:8765`).
- **Showcase & 3D animation rebuild (developers):** see step 4 below.

### 1. Clone and install (RC5.3)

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

For the product runtime, use the dedicated `MODELVERSE_RUNTIME_*` variables documented in [runtime-models.toml](runtime-models.toml) and [runtime setup](docs/rc53-runtime-setup.md). Never commit `.env` or expose credentials in the browser. The existing local workspace's historical model profile is configured separately.

```powershell
Copy-Item .env.example .env
```

The full local workbench also supports the existing model profile in [models.toml](models.toml). Obtain a provider key (for example from [NVIDIA Build](https://build.nvidia.com/)) and follow [.env.example](.env.example) for the corresponding local slot. You can explore recorded cases without credentials. Real inference requires a configured route and consent to send the corpus. Optional metered calls require explicit authorization and a budget. For the optional gateway, see the [OmniRoute evidence and reproducible probe](evidence/omniroute.json).

### 3. Start the workspace

```powershell
.\.venv\Scripts\python.exe -m modelverse
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The same service serves the browser and API. The previous `.dissentra/data` path and `DISSENTRA_DATA_DIR` remain supported. `MODELVERSE_DATA_DIR` explicitly selects a different directory. The legacy CLI and Python imports still work.

Select **Explore recorded case** for a read-only view of the captured synthetic investigation and subsequent reopening. Replay requires no API key. [Open the public demo and replay](https://modelverse.prathkap.in/) or use the [offline copy](submission/replay/index.html).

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
- Public live inference is restricted to curated cases and has no durable quota, approval or Irys custody store. Historical live strategy comparisons use synthetic cases; they do not establish an accuracy advantage. OCR and full hosted multi-user approval remain outside the qualified scope.


## Backup and rollback

Stop the local server that owns the data directory before backing up. The command creates a verified snapshot in a new directory. Restore always targets a new directory, so rollback is selecting your previous data directory again rather than overwriting it.

```powershell
.\.venv\Scripts\python.exe -m modelverse.state backup .dissentra\data .dissentra/backup-1
.\.venv\Scripts\python.exe -m modelverse.state restore .dissentra/backup-1 .dissentra/restored-data
$env:MODELVERSE_DATA_DIR = (Resolve-Path .dissentra/restored-data).Path
.\.venv\Scripts\python.exe -m modelverse
```

Keep state snapshots private. For the verified deployment boundary and container instructions, see the [submission kit](submission/README.md).
