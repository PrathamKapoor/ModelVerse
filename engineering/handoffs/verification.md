# Verification handoff G-01

The independent suite finished with **42 of 42 checks passed in 10.29 seconds**. Run it from the repository root with pytest 9.0.2.

```powershell
..\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp ('.dissentra/pytest-' + [guid]::NewGuid().ToString('N')) tests
```

The unique workspace temp root avoids the inaccessible Windows pytest temp directory on the development machine. Test paths are `tests/test_quorum.py`, `tests/test_runner.py`, `tests/test_api.py`, `tests/test_provider_policy.py`, `tests/test_benchmark.py`, and the orchestration lead's `tests/test_intelligence.py`.

| Acceptance | Evidence |
|---|---|
| T01–T04 | Immutable brief and new version, material ambiguity blocks, exact locator and fabricated/missing evidence tests |
| T05–T09 | Known copied reports, identical content, probable lineage, semantic failure despite exact quote, metadata-only access |
| T10–T15 | Opening payload inspection, missing seat barrier, phase checkpoints, dissent and contradiction, hard exclusions, evidence gate |
| T16 | Live provider attempts and token receipts in `evidence/benchmark.json` and `evidence/live-procurement.json` |
| T17 | OmniRoute 3.8.56 verified through the product adapter in `evidence/omniroute.json` |
| T18–T19 | Simulated timeout, invalid JSON, 429 cooldown and configured pricing policy. Numbered Adaption keys preserve provider account selection. |
| T20–T24 | Agent-executed six-tool discovery, real mutations and restart are in `evidence/blackboard-mcp.json`. |
| T25–T28 | Dropped-ack simulation, abrupt real app recovery receipt, cancellation, duplicate idempotency, stale approvals, concurrent lineage, one explicit budget amendment |
| T29–T30 | Sources remain input data and typed artifacts cannot mutate the investigation. Origin, host, body size and export boundaries checked. No arbitrary-URL retrieval is exposed. |
| T31–T32 | Integrated browser and separate fixture action evidence in `evidence/browser-full.json` and `evidence/browser-smoke.json` |
| T33 | AO session unavailable in this release |
| T34 | Public Crossref metadata evidence in `evidence/crossref.json`. Discovery metadata cannot support full-text claims. |
| T35 | Escaped HTML export, stable links and secret-free synthetic data, with real export in `evidence/live-procurement-irys.json` |

The controlled concurrency regression reproduced a review acknowledgement overwriting a newer revision link before the application fix. The green test preserves both the version-bound review and its successor after a delayed acknowledgement. Other recovery cases preserve completed phases and make uncertain invocation usage explicit. The latest scope-dispute regression records two attributed secondary report rows against the primary lab row and leaves the Aster hard-constraint failure unchanged.

## Live comparison

`evidence/benchmark.json` records one labelled synthetic procurement case per mode. Ground truth came from the fixture's measured primary passages and was withheld from model prompts as an expected label. All modes selected Bram. The verified result was qualified despite weaker material claims and preserved its own basis in Irys revision 75.

| Mode | Correct | Attempts | Input / output tokens | Elapsed polling |
|---|---:|---:|---:|---:|
| Single | 1/1 | 1 | 2,519 / 692 | Unmeasured |
| Vote | 1/1 | 3 | 7,650 / 2,064 | 16.89 s |
| Council | 1/1 | 10 | 32,857 / 5,192 | 41.70 s |
| Verified | 1/1 | 19 | 68,561 / 11,041 | Unmeasured |

Verified mode resolved 3/3 labelled origin pairs and 2/2 expected hard constraint exclusions. It verified 29/29 quote occurrences for integrity and classified 3/13 material claims outside supported status. The semantic classifications were model-assisted and independently quote-checked. No independent semantic ground-truth accuracy rate is claimed. Verified used 13 valid outputs and six invalid outputs across an interrupted, resumed run. Its single authorized amendment expanded the call ceiling from 18 to 24 and added 360 seconds without expanding the token or spend caps. The report retains the observed earlier partial outcome.

The reused single run used the same first model and corpus with its original 16-call and 360-second caps. Three-seat modes used two effective model families with independently dispatched requests and a repeated model. Freeform opening positions are carried as unresolved, with no certified opposing vote inferred from a conditional formulation. No unanimous wrong opening was observed. The forced-wrong-majority unit case independently shows two false Aster votes cannot override measured exclusions. Actual model usage on the NVIDIA developer routes recorded zero credits.

The final projection and typed stance regression exercise the latest source. The live revision-75 dossier and its evidence report remain historical artifacts from the pre-projection execution.

`python scripts/benchmark.py --live-consent --url http://127.0.0.1:8765` runs all strategies against the controlled case. `--existing-verified` and `--existing-single` reuse matching live runs. `python scripts/benchmark.py --refresh-verified 0aff1a1ad8984c09936a632ddf1d1d50` reads the already recorded dossier after recovery without dispatching inference. The runner refuses non-loopback targets and checks all selected NVIDIA developer routes are declared free.

The comparison is descriptive. The four identical correct candidate decisions do not establish superiority in accuracy. Full verification additionally produced explicit provenance and scope, hard-constraint evidence and durable custody at higher inference usage.
