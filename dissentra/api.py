"""Local FastAPI entry point for the Dissentra investigation workspace."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .blackboard import Blackboard
from .intelligence import registry
from .providers import ProviderError, Providers
from .quorum import build_sources
from .report import rendered_html, rendered_markdown
from .retrieval import RetrievalError, crossref
from .runner import ACTIVE, Runner
from .schemas import ConnectionInput, ResumeInput, ReviewInput, RevisionInput, RunInput, SearchInput
from .store import Conflict, Store, canonical, digest, event, now, timestamp

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent / "web"
LOOPBACK = {"127.0.0.1", "localhost", "[::1]"}


def create_app(data_dir=None, providers=None, blackboard=None):
    data_dir = Path(data_dir or os.environ.get("DISSENTRA_DATA_DIR", ROOT / ".dissentra" / "data"))
    store = Store(data_dir)
    providers = providers or Providers(ROOT)
    blackboard = blackboard or Blackboard(data_dir)
    runner = Runner(store, providers, blackboard)
    discovery = asyncio.Lock()
    review_jobs = set()

    @asynccontextmanager
    async def lifespan(_):
        lease = sqlite3.connect(data_dir / "worker.sqlite3", timeout=0)
        try:
            lease.execute("BEGIN EXCLUSIVE")
            runner.restore()
            yield
        finally:
            await runner.shutdown()
            lease.close()

    app = FastAPI(title="Dissentra", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOOPBACK))
    app.state.store = store
    app.state.runner = runner

    @app.middleware("http")
    async def local_guard(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin:
                parts = urlsplit(origin)
                if parts.scheme not in ("http", "https") or parts.netloc != request.headers.get("host"):
                    return JSONResponse({"detail": "Cross-origin writes are not permitted."}, status_code=403)
            media = request.headers.get("content-type", "").split(";")[0]
            if media and media != "application/json":
                return JSONResponse({"detail": "Send JSON request bodies."}, status_code=415)
            limit = 180_000
            length = request.headers.get("content-length")
            if length and (not length.isdecimal() or int(length) > limit):
                return JSONResponse({"detail": "Request exceeds the local body limit."}, status_code=413)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > limit:
                    return JSONResponse({"detail": "Request exceeds the local body limit."}, status_code=413)
            request._body = bytes(body)
            if hasattr(providers, "contains_secret") and providers.contains_secret(body.decode("utf-8", errors="replace")):
                return JSONResponse({"detail": "Remove configured credentials from submitted data."}, status_code=422)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_failure(_, error):
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": issue["loc"], "msg": issue["msg"], "type": issue["type"]} for issue in error.errors()
        ]})

    @app.exception_handler(Conflict)
    async def conflict(_, error):
        return JSONResponse(status_code=409, content={"detail": str(error)})

    def find(run_id):
        run = store.get(run_id)
        if run is None:
            raise HTTPException(404, "Investigation not found.")
        return run

    def present(run):
        return {key: item for key, item in run.items() if key not in ("checkpoints", "cancel_requested")}

    def create(spec, key=None, parent=None):
        body = spec.model_dump(mode="json")
        if hasattr(providers, "contains_secret") and providers.contains_secret(canonical(body)):
            raise HTTPException(422, "Remove configured credentials from submitted data.")
        run, inserted = store.create(body, build_sources(body["sources"]), key, parent)
        if inserted:
            runner.start(run)
        return present(run)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/ready")
    async def ready():
        result = await blackboard.inspect()
        return JSONResponse({"status": "ready" if result["status"] == "available" else "partial",
                             "irys": result["status"]},
                            status_code=200 if result["status"] == "available" else 503)

    @app.get("/v1/connections")
    async def connections():
        return {"routes": providers.list(), "irys": await blackboard.inspect(),
                "optional": {"AO": "unavailable", "retrieval": "Crossref bibliographic discovery", "OmniRoute":
                "configured" if any(row["id"] == "omniroute" for row in providers.list()) else "unavailable"}}

    @app.post("/v1/connections/{slot}/test")
    async def connection_test(slot: str, spec: ConnectionInput):
        if not spec.consent:
            raise HTTPException(400, "Confirm permission for a remote inference test.")
        try:
            providers.admit(slot, False)
            async with runner.capacity:
                result = await providers.invoke(slot, 'Return exactly one JSON object {"status":"ok"}.',
                                                {"probe": "Dissentra connection test"}, 128, 25)
            output = result.pop("output_text")
            try:
                valid = json.loads(output or "") == {"status": "ok"}
            except (TypeError, ValueError):
                valid = False
            return {"status": "live" if valid else "invalid_output", **result}
        except ProviderError as exc:
            return JSONResponse(status_code=424, content={"detail": str(exc), **exc.to_dict()})

    @app.get("/v1/runs")
    async def list_runs():
        fields = ("id", "title", "objective", "mode", "status", "phase", "created_at", "verdict",
                  "version", "parent_id", "superseded_by")
        return {"runs": [{**{field: row.get(field) for field in fields},
                          "source_count": len(row["sources"])} for row in store.all()]}

    @app.post("/v1/runs", status_code=202)
    async def start_run(spec: RunInput, request: Request):
        key = request.headers.get("idempotency-key")
        if key and len(key) > 128:
            raise HTTPException(400, "Idempotency key exceeds 128 characters.")
        return create(spec, key)

    @app.get("/v1/runs/{run_id}")
    async def get_run(run_id: str):
        return present(find(run_id))

    @app.get("/v1/runs/{run_id}/events")
    async def events(run_id: str, after: int = 0):
        return {"events": [row for row in find(run_id)["events"] if row["seq"] > after]}

    @app.get("/v1/runs/{run_id}/council")
    async def council(run_id: str):
        artifacts = find(run_id)["artifacts"]
        return {name: artifacts.get(name, []) for name in ("openings", "reviews", "revisions")}

    @app.get("/v1/runs/{run_id}/claims")
    async def claims(run_id: str):
        return find(run_id)["artifacts"].get("verification", {})

    @app.get("/v1/runs/{run_id}/decision")
    async def current_decision(run_id: str):
        run = find(run_id)
        return {"status": run["status"], "decision": run["decision"], "error": run["error"]}

    @app.post("/v1/runs/{run_id}/cancel")
    async def cancel(run_id: str):
        return present(await runner.cancel(find(run_id)))

    @app.post("/v1/runs/{run_id}/resume")
    async def resume(run_id: str, amendment: ResumeInput | None = None):
        run = find(run_id)
        if run_id in review_jobs:
            raise HTTPException(409, "The advisory review is still synchronizing.")
        if run["status"] in ACTIVE:
            return present(run)
        if run["status"] not in {"partial", "failed", "cancelled"}:
            raise HTTPException(409, "This investigation cannot resume. Create a revision to change inputs.")
        if run["id"] in runner.tasks:
            raise HTTPException(409, "The previous worker is still ending. Retry in a moment.")
        if amendment and (amendment.extend_seconds or amendment.max_calls is not None):
            if run["error"] and run["error"]["code"] == "irys_pending":
                raise HTTPException(409, "Persistence-only recovery does not need an inference budget change.")
            previous_calls = run["request"]["max_calls"]
            amended_calls = amendment.max_calls if amendment.max_calls is not None else previous_calls
            if amended_calls < previous_calls or run.get("budget_amendments"):
                raise HTTPException(409, "A run permits one bounded budget extension. Use a revision for further changes.")
            prior_deadline = run["deadline"]
            if amendment.extend_seconds:
                run["deadline"] = max(timestamp(), prior_deadline) + amendment.extend_seconds
            run["request"]["max_calls"] = amended_calls
            run["budget_amendments"] = [{"time": now(), "prior_max_calls": previous_calls, "max_calls": amended_calls,
                                        "prior_deadline": prior_deadline, "deadline": run["deadline"]}]
            event(run, run["phase"], "An explicit budget amendment authorized resuming from saved checkpoints.")
        if run["deadline"] <= timestamp() and run["error"] and run["error"]["code"] != "irys_pending":
            raise HTTPException(409, "The original execution deadline is exhausted. Create a new revision.")
        if run["error"] and run["error"]["code"] == "irys_pending":
            run["deadline"] = timestamp() + 90
        run.update(status="queued", error=None, cancel_requested=False)
        event(run, run["phase"], "Resume requested. Completed calls remain checkpointed.")
        store.save(run)
        runner.start(run)
        return present(run)

    @app.post("/v1/runs/{run_id}/review")
    async def review(run_id: str, spec: ReviewInput):
        run = find(run_id)
        existing = run["review"]
        if existing and all(existing[key] == value for key, value in spec.model_dump().items()):
            return present(run)
        if existing or run["version"] != spec.version or run["superseded_by"] or not run["decision"]:
            raise HTTPException(409, "Review needs the current, unreviewed dossier version.")
        if run["status"] not in {"blocked", "awaiting_review"}:
            raise HTTPException(409, "The dossier is awaiting an execution or persistence checkpoint.")
        if spec.decision == "approve" and run["status"] != "awaiting_review":
            raise HTTPException(409, "A blocked dossier cannot be approved.")
        run["review"] = {**spec.model_dump(), "time": now(), "dossier_digest": run["decision"]["digest"]}
        run["status"] = "completed"
        event(run, "decision", f"Recorded advisory review: {spec.decision}.")
        if run["mode"] == "verified":
            run["irys"]["status"] = "pending"
            run["irys"]["outbox_key"] = digest(run["review"])
            run["status"] = "partial"
            run["error"] = {"code": "irys_pending", "message": "Advisory review saved. Blackboard acknowledgement pending."}
            store.save(run)
            review_jobs.add(run_id)
            try:
                async with asyncio.timeout(90):
                    receipt = await blackboard.sync(run)
                    if "parent_reconciliation" in run["irys"]:
                        receipt["parent_reconciliation"] = run["irys"]["parent_reconciliation"]
                    run["irys"] = receipt
            except Exception as exc:
                run["irys"]["error"] = getattr(exc, "code", type(exc).__name__)
            finally:
                review_jobs.discard(run_id)
            if run["irys"]["status"] == "synced":
                run.update(status="completed", error=None)
        store.save(run)
        return present(run)

    @app.post("/v1/runs/{run_id}/revise", status_code=202)
    async def revise(run_id: str, spec: RevisionInput):
        parent = find(run_id)
        if parent["version"] != spec.version or parent["status"] in ACTIVE or run_id in review_jobs:
            raise HTTPException(409, "Wait for the current execution checkpoint before revising.")
        try:
            body = RunInput.model_validate({**parent["request"], "objective": spec.objective or parent["objective"],
                              "sources": [*parent["request"]["sources"], *[item.model_dump() for item in spec.additional_sources]],
                              "constraints": parent["request"]["constraints"] if spec.constraints is None else
                              [item.model_dump() for item in spec.constraints], "consent": spec.consent})
        except ValueError:
            raise HTTPException(422, "Revised inputs exceed a corpus or run policy limit.") from None
        return create(body, parent=parent)

    @app.get("/v1/demo")
    async def demo():
        return json.loads((ROOT / "fixtures" / "procurement.json").read_text(encoding="utf-8-sig"))

    @app.post("/v1/research/search")
    async def discover(spec: SearchInput):
        if not spec.consent:
            raise HTTPException(400, "Confirm permission to send this bibliographic query to Crossref.")
        if discovery.locked():
            raise HTTPException(429, "A bibliographic search is already running.")
        async with discovery:
            try:
                return await crossref(spec.query)
            except RetrievalError as exc:
                raise HTTPException(424, str(exc)) from None

    @app.get("/v1/skills")
    async def skills():
        return {"skills": registry()}

    @app.get("/v1/evaluation")
    async def evaluation():
        path = ROOT / "evidence" / "benchmark.json"
        return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {"cases": [], "results": []}

    @app.get("/v1/runs/{run_id}/export")
    async def export(run_id: str, format: str = "json"):
        run = present(find(run_id))
        headers = {"Content-Disposition": f'attachment; filename="dissentra-{run_id}.{format}"'}
        if format == "json":
            return JSONResponse(run, headers=headers)
        if format == "irys":
            if run["irys"]["status"] != "synced":
                raise HTTPException(409, "Blackboard has not acknowledged this dossier.")
            return JSONResponse(await blackboard.export(run_id), headers={**headers, "Content-Disposition":
                                f'attachment; filename="dissentra-irys-{run_id}.json"'})
        if format == "md":
            return PlainTextResponse(rendered_markdown(run), headers=headers)
        if format == "html":
            return HTMLResponse(rendered_html(run), headers=headers)
        raise HTTPException(400, "Use json, md, html, or irys.")

    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html")

    app.mount("/static", StaticFiles(directory=WEB), name="static")
    return app


app = create_app()
