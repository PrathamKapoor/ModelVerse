# ModelVerse requirement traceability

The identifiers retain the predecessor specifications' order and meaning. The inherited documents spell features F-01 to F-25. Historical evidence refers to the earlier release, not an exact ModelVerse candidate. **PASS** below requires candidate-specific evidence. **BLOCKED** indicates a missing external gate. **NOT RUN** indicates candidate-level verification is pending. **DEFERRED** indicates work outside the active release cut.

## Product requirements

| ID | Requirement | Implementation / evidence anchor | Candidate disposition |
| --- | --- | --- | --- |
| F01 | Create workspace and immutable brief | API run idempotency and revision fixtures | NOT RUN |
| F02 | Ingest text and Markdown with exact locators | Quorum byte/hash and locator fixtures | NOT RUN |
| F03 | Live research adapter and access classification | Historical [Crossref receipt](../evidence/crossref.json) | NOT RUN |
| F04 | MOSAIC research brief and alternatives | Research phase and captured dossier | NOT RUN |
| F05 | Provider registry and effective model | Connections and provider policy tests | NOT RUN |
| F06 | OmniRoute smoke and real product route | Historical [gateway receipt](../evidence/omniroute.json) | NOT RUN |
| F07 | Authorized direct API and usage | Provider tests and current live receipts to be reconciled | NOT RUN |
| F08 | Independent openings | Runner role isolation fixtures | NOT RUN |
| F09 | Peer review with preserved dissent | Runner review fixtures and captured artifacts | NOT RUN |
| F10 | Resource policy and spending limits | Provider and run-cap tests. Hosted quota gate separate. | NOT RUN |
| F11 | Claim mapping and source links | Quorum ledger and citations | NOT RUN |
| F12 | Root lineage and unknown origin | Quorum origin fixtures | NOT RUN |
| F13 | Semantic support distinct from integrity | Quorum classification fixtures | NOT RUN |
| F14 | Decision gate and hard-constraint override | Quorum decision tests and historical procurement | NOT RUN |
| F15 | Real Blackboard custody and restart | MCP runner and historical [Blackboard receipt](../evidence/blackboard-mcp.json) | NOT RUN |
| F16 | Versioned approval and revision | API stale-approval fixtures and historical [reopening receipt](../evidence/candidate-revision-proof.json) | NOT RUN |
| F17 | Resume and cancellation | Runner checkpoint/call-cap fixtures and historical [abrupt process recovery](../evidence/blackboard-app-recovery.json) | NOT RUN |
| F18 | Evidence and board exports | Report/API tests and captured [actual export](../evidence/candidate-procurement-irys.json) | NOT RUN |
| F19 | Comparison with explicit evidence scope | Historical four-mode [benchmark](../evidence/benchmark.json). Current [deterministic extension](../evidence/modelverse-quorum-benchmark.json) passed 23/23 without inference. | NOT RUN (new live comparison) |
| F20 | AO bounded external session | Optional runtime and authorization | DEFERRED |
| F21 | Promptfoo local evaluation | Optional evaluation adapter | DEFERRED |
| F22 | Bounded PDF and page locators | Raised to P0 by ModelVerse scope. Verify through actual ingestion and cited page. | NOT RUN |
| F23 | Multiple evidence retrievers | Crossref and explicit allowlist where acquisition is safely supported | NOT RUN |
| F24 | Hardware/model scheduling | Local lifecycle is outside the core release | DEFERRED |
| F25 | Continuous Blackbox | Fault-injection checks exist separately from full continuous scheduling. | DEFERRED |

## Acceptance tests

| ID | Acceptance | Reproduction / evidence | Candidate disposition |
| --- | --- | --- | --- |
| T01 | Valid immutable brief | API create and revision | NOT RUN |
| T02 | Material ambiguity stops | Runner ambiguity fixture | NOT RUN |
| T03 | Exact upload hash and locator | Quorum exact-bytes fixture | NOT RUN |
| T04 | Fabricated source or locator rejected | Quorum integrity fixtures | NOT RUN |
| T05 | Known copies group | Quorum procurement origins | NOT RUN |
| T06 | Same bytes preserve metadata and group | Quorum duplicate-file fixture | NOT RUN |
| T07 | Similar text remains probable or unknown | Quorum similarity fixture | NOT RUN |
| T08 | Accurate quote may lack semantic support | Quorum exact-quote semantic tests | NOT RUN |
| T09 | Metadata stays unverified as full text | Quorum metadata-only fixture | NOT RUN |
| T10 | Opening barrier | Runner context isolation | NOT RUN |
| T11 | Missing seat blocks or resumes appropriately | Runner missing-seat fixture | NOT RUN |
| T12 | Review and changed position preserve versions | Runner fixtures and historical council artifact | NOT RUN |
| T13 | Dissent visible in dossier and Irys | Quorum dissent fixture and historical MCP packet | NOT RUN |
| T14 | Hard-limit violation overrides popular vote | Quorum procurement fixture | NOT RUN |
| T15 | Unsupported material claim blocks or qualifies | Quorum gate fixtures | NOT RUN |
| T16 | Real direct inference | Current redacted provider evidence needed | NOT RUN |
| T17 | Real OmniRoute inference | Historical [gateway receipt](../evidence/omniroute.json) | NOT RUN |
| T18 | Missing key, timeout, 429 and malformed result | Provider/runner policy fixtures | NOT RUN |
| T19 | Unknown cost and free/metered admission | Provider policy fixtures | NOT RUN |
| T20 | Real MCP discovery and exact tool list | Blackboard standalone check | NOT RUN |
| T21 | Real board record and grounding | Blackboard standalone check | NOT RUN |
| T22 | Identical MCP idempotency keys | Blackboard standalone check | NOT RUN |
| T23 | Challenge reopens scoped decision | Historical [revision receipt](../evidence/candidate-revision-proof.json), rerun required | NOT RUN |
| T24 | Process restart preserves packet | Historical [restart receipt](../evidence/blackboard-live-reopen.json), rerun required | NOT RUN |
| T25 | Crash between board mutation and local ack | Real subprocess tests, historical [receipt](../evidence/blackboard-app-recovery.json) | NOT RUN |
| T26 | Cancellation fences late results | Runner cancellation fixture | NOT RUN |
| T27 | Duplicate request idempotency | API idempotency/conflict fixture | NOT RUN |
| T28 | Stale approval denied after revision | API supersession and historical receipt | NOT RUN |
| T29 | Source instructions remain inert | Runner typed-artifact fixture | NOT RUN |
| T30 | Safe ingestion and path/size boundary | API origin/body test, acquisition restrictions and ingestion suite | NOT RUN |
| T31 | Browser creation, inspection, export and reopen | Recorded replay, frozen revision and downloadable export verified locally at 360px and 1440px. Historical [live browser test](../evidence/browser-full.json) is separate. | NOT RUN (new live end-to-end) |
| T32 | Optional integration unavailable without an app failure | Connections and browser behavior with discovery disabled | NOT RUN |
| T33 | Actual AO bounded session | Optional AO runtime | DEFERRED |
| T34 | Live research beyond fixture metadata | Historical [Crossref receipt](../evidence/crossref.json), scoped search | NOT RUN |
| T35 | Redacted reproducible exports | Off-line replay checks, API export escaping, final artifact scan | NOT RUN |

## Historical benchmark cases

| ID | Case | Evaluation path | Candidate disposition |
| --- | --- | --- | --- |
| B01 | Syndicated reports vs primary lab | Quorum root and gate; historical real four-mode comparison | NOT RUN |
| B02 | Changed requirement invalidates old decision | API revision and historical living-decision receipt | NOT RUN |
| B03 | Strong exact primary claim | Quorum integrity and support fixture | NOT RUN |
| B04 | Wrong consensus violates hard limit | Quorum adversarial vote fixture | NOT RUN |
| B05 | Relevant document inaccessible | Inaccessible/metadata-only Quorum fixtures | NOT RUN |
| B06 | Embedded instruction inside source | Runner typed-artifact fixture | NOT RUN |
| B07 | Accurate quote used for unrelated claim | Quorum integrity/semantic fixture | NOT RUN |
| B08 | Interrupted decision process | Runner fixture and real process-fault harness | NOT RUN |
| B09 | Apparent independence without lineage | Quorum unknown-root fixture | NOT RUN |
| B10 | Two of three required seats return | Runner missing-seat threshold | NOT RUN |

## Release gates

| ID | Gate | Current dependency | Disposition before candidate freeze |
| --- | --- | --- | --- |
| G0 | Eligibility and cutoff | Participant dashboard, license/reuse and field confirmation | BLOCKED |
| G1 | Live dependencies | All worker slots, both numbered Adaption routes, direct model, real MCP and optional gateway evidence | NOT RUN |
| G2 | Complete functional workflow | Exact candidate, including current living-decision verification | NOT RUN |
| G3 | Security and recovery | Local and hosted scopes evaluated separately | NOT RUN |
| G4 | Browser, accessibility and replay | Windows/Linux CI, actual browser checks and new screenshots | NOT RUN |
| G5 | Reproducibility and backup | Clean clone, manifests, authoritative lockfiles and safe local restore; exact Windows/Linux/container receipts | NOT RUN |
| G6 | Submission deliverables | Owner-reviewed [submission kit](../submission/README.md) plus portal fields and verified URLs | BLOCKED |
| G7 | Hosted isolation and durability | Existing authorized host, auth, per-account admission and restart proof | BLOCKED |
| G8 | Independent review after freeze | Review and rerun exact candidate tree | NOT RUN |

## Added ModelVerse coverage

| Check | Anchor | Scope |
| --- | --- | --- |
| Legacy data, CLI and imports | Candidate handoff plus migration tests | Local, no implicit empty database |
| Numbered account binding | Provider-policy fixtures and redacted real usage | Direct inference and product admission are distinct |
| Fixture browser without model dispatch | CI Chromium smoke, Windows local pass | Recorded local replay, no browser external resources |
| Static fallback | [Read-only static replay](../submission/replay/index.html), Windows local pass | Embedded historical case data only, verified in an offline Chromium context |
| Deterministic benchmark | 23/23 synthetic Quorum cases, including 10/10 held-out cases. [Result](../evidence/modelverse-quorum-benchmark.json) | Code checks with supplied judgments. The previous four modes' live results are separate. |
| Container profile | [Local container guide](../submission/LOCAL-CONTAINER.md) and CI job | Local bridge and persisted state only. Hosted remains gated. |
