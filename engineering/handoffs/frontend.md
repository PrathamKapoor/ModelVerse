task_id: F-01
status: implemented and browser-verified against the full live verified council
summary: Original responsive investigation workspace with same-origin API, independent artifact browsing, run recovery and version-bound human review.
files_created:
  - dissentra/web/index.html
  - dissentra/web/style.css
  - dissentra/web/app.js
  - dissentra/web/new.js
  - dissentra/web/views.js
  - scripts/browser-smoke.cjs
  - evidence/browser-smoke.json
  - evidence/browser-full.json
  - evidence/browser/*.png
interfaces_implemented:
  - Investigation history and progress, decision brief, safe UTF-8 text/Markdown import and source preview.
  - Synthetic procurement dossier loader and user-approved Crossref metadata discovery.
  - Model seat selection, route status, attempt/time/token/credit limits, consent and idempotent submission.
  - Polled run timeline, checkpoint rail, isolated openings, objections, revisions, claims and evidence relationships.
  - Shared source origins, verified quote links, scope-disputed measurements, constraint outcomes and unresolved council positions.
  - Version-scoped human review, cancel/resume, one authorized recovery budget amendment and immutable revised versions.
  - Decision browsing, source deep links, qualitative rubric, JSON/Markdown/HTML downloads and Irys report downloads when Blackboard acknowledges a dossier.
  - Provider registry, free-only connection probe control, Irys tool discovery and receipts, parent-board reconciliation and the benchmark strategy comparison table.
tests_executed:
  - Node syntax checks for all browser modules and scripts/browser-smoke.cjs
  - Chromium Playwright 1.57 browser smoke against FastAPI and the completed verified run 3c35c90d99aa4ebc9575d6c5f536eed8
  - Browser intercepted fixture for explicit state mutations and disclosure conditions
  - Visual inspection of desktop and mobile workspace, composition and verified dossier screens
test_results:
  - 21 live-API browser check groups passed on the verified run awaiting advisory human review, including real Crossref metadata, measurement disputes, source deep links, the rubric and real Irys report download.
  - 7 controlled browser groups passed for cancel/resume, recovery amendment, disclosure of disputed measurements, reconciliation and unresolved positions, version-bound approval, consent-bound revision and prior-version navigation.
  - Widths 320/390/768/1440px and keyboard skip link passed. Zero browser page errors.
live_integrations_verified:
  - Browser used the actual FastAPI service, Crossref retrieval, the stored model and council artifacts and Blackboard MCP discovery, receipts and report.
assumptions:
  - FastAPI serves index.html at / and browser assets at /static.
  - The read-only browser regression consumes an existing run ID. The Crossref option dispatches one public metadata query, and the fixture action option intercepts requests.
known_limitations:
  - The browser mutation checks use controlled intercepted requests. Any separate real API approval and process restart are recorded by the integration lead.
  - File picker supports UTF-8 text/Markdown and Crossref attaches bibliographic metadata.
  - Operator credentials remain server configured. The UI exposes safe model selection and a free-route connectivity probe.
security_considerations:
  - Provider and source content is rendered using text nodes. Links stay same-origin and scripts are local.
  - Source uploads remain local until explicit remote inference consent and submission.
  - Connection tests require a free route configured by the operator.
remaining_work:
  - No frontend implementation blocker. Repeat the live check on the final release candidate after any UI or API changes.
integration_instructions:
  - Start the local backend, npm ci, npx playwright install chromium
  - node scripts/browser-smoke.cjs RUN_ID
  - DISSENTRA_ASSERT_FULL=1 requires actual verified claims, peer reviews, a decision and acknowledged Irys records.
  - DISSENTRA_BROWSER_CROSSREF=1 opts into the live Crossref query.
  - DISSENTRA_BROWSER_FIXTURE_ACTIONS=1 opts into controlled action checks.
evidence_locations:
  - evidence/browser-full.json
  - evidence/browser-smoke.json
  - evidence/browser/
