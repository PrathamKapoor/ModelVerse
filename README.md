# Dissentra

### *Make disagreement inspectable.*

Dissentra is a local research and decision workspace. It lets a council of models review the same evidence independently, challenge one another, and produce a dossier whose claims, source lineage, and constraints can be checked before a human acts.

---

## Why Dissentra?

Three agents can agree while citing three copies of the same report. Dissentra shows how many agents agreed, which passages they cited, and where those passages came from. If a recommendation misses a hard requirement, the measured result governs the decision.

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

### Evidence Desk

![Dissentra evidence desk showing published and measured throughput](evidence/browser/measurement-disputes.png)

### Decision Dossier

![Dissentra decision dossier showing the selected and excluded options](evidence/browser/decision-desktop.png)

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

### 1. Clone and install

Install Python 3.12, Node.js 18 or later, and Git. The recorded setup used Windows and Node.js 24.

```powershell
git clone https://github.com/PrathamKapoor/Dissentra.git
cd Dissentra
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe scripts\install_blackboard.py
```

### 2. Configure models

```powershell
Copy-Item .env.example .env
```

Get an API key from [NVIDIA Build](https://build.nvidia.com/) and set `NVIDIA_API_KEY` locally for the default demo. `NIM_2_API_KEY` and `NIM_3_API_KEY` override that key for their respective slots. You can open the workspace without credentials. Model execution requires a configured route and explicit consent to send the corpus.

Optional Adaption routes use `ADAPTION_1_API_KEY` for GLM-5.2 and `ADAPTION_2_API_KEY` for DeepSeek. Their credit-priced calls require `DISSENTRA_ENABLE_METERED=true` and explicit authorization with a positive credit ceiling. The shared Adaption key is opt-in. For the optional gateway, see the [OmniRoute evidence and reproducible probe](evidence/omniroute.json).

### 3. Start the workspace

```powershell
.\.venv\Scripts\python.exe -m dissentra
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). This serves both the UI and API. The database initializes automatically under the ignored `.dissentra/data` directory. Set `DISSENTRA_DATA_DIR` to use a different local directory. Retain that directory to reopen investigations after a restart.

## Demo Flow

1. Select **New investigation** and **Load demo dossier**. The procurement case is synthetic.
2. Inspect the corpus and the budget, then authorize inference and start the verified council. The default uses three independent seats across two model families.
3. In **Evidence**, compare the reports that cite the same bulletin with the independent lab measurements.
4. In **Decision**, inspect Bram's 1,120 USD cost and 212 jobs/hour throughput, the excluded candidates and the uncertainty that remains.
5. Record a version-specific advisory review, download a dossier or Blackboard report, and reopen the run after restarting the service.

The [candidate dossier](evidence/candidate-procurement.json) and [revision proof](evidence/candidate-revision-proof.json) capture the real workflow. A [public-source architecture dossier](evidence/public-database-dossier.json) captures an abstention.

## Verification & Testing

```powershell
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m pytest -q --basetemp .dissentra\pytest-run tests
.\.venv\Scripts\python.exe -m scripts.test_blackboard
.\.venv\Scripts\python.exe -m scripts.test_irys_recovery
npm ci
npx playwright install chromium
$env:DISSENTRA_ASSERT_FULL = '1'
node scripts/browser-smoke.cjs YOUR_VERIFIED_RUN_ID
```

The browser assets are served directly and require no frontend build. The recorded candidate passed 42 deterministic and API tests plus live MCP, browser and process recovery checks. The [benchmark](evidence/benchmark.json) covers one synthetic case. All four strategies selected Bram.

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
- Crossref discovery returns bibliographic metadata. The supported corpus inputs are pasted text and text or Markdown uploads.
- Hard numeric limits use exact primary lines such as `Bram total cost: 1120 USD`. Semantic review is model-assisted and can abstain.
- The comparison covers one synthetic case. Adaption inference, AO, Promptfoo and PDF ingestion are outside the qualified workflow.
