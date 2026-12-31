# Shared contracts v1

Python 3.12, FastAPI, SQLite and same-origin static app. One bounded lifecycle coordinator. Source IDs S1... and exact line locators L1, L2... scoped to immutable run source versions. SQLite owns lifecycle and an Irys sync checkpoint. Irys owns analytical records and packets. JSON is the wire format.

API routes
- GET /v1/runs -> {runs:[{id, title, objective, mode, status, phase, created_at, verdict, version}]}
- POST /v1/runs -> 202 full run. Body {title, objective, constraints:[{metric,op,value,unit}], sources:[{title,text,kind?,identifier?,origin?,origin_basis?}], mode:"verified"|"council"|"vote"|"single", seats:[slot], consent:true, max_calls, max_seconds, max_tokens, allow_unknown_cost:false}. Source kind primary/report/other. op <=, >=, ==. POST optional Idempotency-Key.
- GET /v1/runs/{id} -> {id,title,objective,mode,status,phase,created_at,verdict,version,brief,sources,artifacts,events,invocations,decision,irys,error,review,parent_id}. artifacts keyed research, openings, reviews, revisions, verification, decision. Each phase data tolerates absent values.
- POST /v1/runs/{id}/cancel or /resume -> full run.
- POST /v1/runs/{id}/review -> {version,decision:"approve"|"reject"|"revise",reason}; response full run.
- POST /v1/runs/{id}/revise -> {version,objective?,additional_sources?:[]}; response new run preserving parent run.
- GET /v1/runs/{id}/export?format=json|md|html. GET /v1/connections -> {routes:[{id,provider,model,status,cost_status}],irys:{status,version,tools},optional:{...}}.
- POST /v1/connections/{id}/test -> redacted status, explicit consent/unknown-cost flags.
- GET /v1/demo -> create-run body for the synthetic procurement dossier. GET /v1/evaluation -> {cases:[],results:[]}.

Run statuses queued/running/waiting/awaiting_review/completed/failed/blocked/cancelled/partial. Verdict supported/qualified/blocked. UI renders errors with detail, plain text only. The dossier UI must render actual phase artifacts and show uncertainty. All workers report interface risks to lead.
