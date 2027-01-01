# Dissentra

Dissentra is a local research and decision workspace. It gathers an inspectable dossier, runs isolated model assessments and anonymous reviews, checks the evidence behind the claims, and records the advisory outcome in Irys Blackboard. Its verification gate can exclude an option that misses a required constraint even when a council member favors it.

## Start locally

Requires Python 3.12, Node.js 18 or later for Blackboard, and an authorized inference account. The tested development environment used Node.js 24.21.0. Open PowerShell in the repository and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe scripts\install_blackboard.py
.\.venv\Scripts\python.exe -m dissentra
```

Open **http://127.0.0.1:8765**. Run history and Blackboard data are stored under the ignored `.dissentra/data` directory. Set `DISSENTRA_DATA_DIR` to use a dedicated local state directory. Keep that directory when restarting.

To configure models, copy `.env.example` to `.env` and populate your authorized numbered keys. A checkout inside the supplied launcher directory can read the existing launcher environment file at runtime. Numbered NVIDIA keys take precedence over `NVIDIA_API_KEY`. Use `ADAPTION_1_API_KEY` for GLM-5.2 and `ADAPTION_2_API_KEY` for DeepSeek. The Adaption shared key is used only with `DISSENTRA_ADAPTION_SHARED=true`. Direct Adaption calls need both `DISSENTRA_ENABLE_METERED=true` and explicit run authorization with a positive credit ceiling. Do not copy credential files into a release package.

The Connections page shows configured resources, metered policy restrictions, and real Blackboard discovery. Use **Test route** to verify NVIDIA inference with a bounded request. Verified mode requires remote inference consent and a corpus. The app sends only the phase's allowed context to the selected providers.

## Demo

1. Open **New investigation** and choose **Load demo dossier**. It is a controlled procurement scenario with two secondary reports and one primary lab source.
2. Review the source preview and hard requirements. Select the default three verified seats. They use two effective models across three separate requests. Authorize remote inference and start.
3. Follow the timeline through research, independent openings, anonymous objections, revisions, and Quorum verification. Inspect Evidence for shared origin, quote checks, and the discrepant measurements.
4. Open Decision. The expected feasible candidate is **Bram**, measured at **1,120 USD** and **212 jobs/hour**. The gate excludes Aster for throughput and Cinder for cost. Any unresolved claims remain visible.
5. Download JSON, Markdown, HTML, or the actual Blackboard report. Use the advisory review control to approve, reject, or request a revision. Each review applies to the displayed dossier version.
6. Restart the app with the same local data directory. Reopen the same history entry and check the board and revision in the dossier. [Recorded process restart proof](evidence/procurement-restart.json)

When a provider produces invalid output or reaches an execution cap, the run retains valid checkpoints. Resume from the same phase. The recovery control can authorize one bounded time and attempt increase while leaving the original brief, token ceiling, and spend ceiling intact.

For a second scenario, use [the public-source database fixture](fixtures/public-database-architecture.json). It compares a shared SQLite WAL file, a SQLite proxy, and PostgreSQL using official documentation. The saved live run abstained because its unresolved material claims prevented an unconditional recommendation. See [its dossier](evidence/public-database-dossier.json).

```powershell
.\.venv\Scripts\python.exe scripts\run_dossier.py fixtures\public-database-architecture.json --consent
```

## Evidence intake

Upload text or Markdown, paste a corpus, or opt into Crossref bibliographic discovery. Crossref results remain metadata-only. For a hard numeric gate, a primary source passage must contain one unambiguous row in the form `Candidate metric: value unit`. For example, `Bram total cost: 1120 USD`. Dissentra preserves the verbatim passage and a line locator. General qualitative claims use isolated semantic review, with explicit abstention when evidence is insufficient.

## Verification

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

The model comparison uses the same labelled dossier and reports actual invocation usage, budget differences, claim integrity, origins, and hard-constraint checks. It makes real developer-tier NVIDIA requests with explicit authorization.

```powershell
.\.venv\Scripts\python.exe scripts\benchmark.py --live-consent --url http://127.0.0.1:8765
```

OmniRoute is an optional external gateway. The probe boots a separate authenticated, NVIDIA-only instance on loopback and tests the pinned route. Use a free-only single-provider gateway configuration for `DISSENTRA_OMNI_FREE_NVIDIA`. Other gateway routes with unbounded cost are withheld. The direct provider adapter remains the default.

```powershell
npm install --prefix .dissentra/omniroute --save-exact omniroute@3.8.56
.\.venv\Scripts\python.exe scripts\omniroute_probe.py --consent --product-run
```

[Architecture and recovery](FLOW.md) · [Verification evidence](TEST-RESULTS.json) · [Release qualification](RELEASE.md) · [Resume development](HANDOFF.md) · [Attribution](THIRD_PARTY.md)
