"""Local FastAPI entry point for the ModelVerse investigation workspace."""
import asyncio
import base64
import binascii
from contextlib import asynccontextmanager
from hashlib import sha256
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
from .ingestion import IngestionError, MAX_PDF_BYTES, VETTED_SOURCES, fetch_vetted_source, parse_pdf_upload
from .providers import ProviderError, Providers
from .quorum import build_sources
from .report import rendered_html, rendered_markdown
from .retrieval import RetrievalError, crossref
from .runner import ACTIVE, Runner
from .schemas import VERIFIED_MODES, ConnectionInput, PdfInput, ResumeInput, ReviewInput, RevisionInput, RunInput, SearchInput, Source, WebInput
from .store import Conflict, Store, canonical, digest, event, now, timestamp

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent / "web"
LOOPBACK = {"127.0.0.1", "localhost", "[::1]"}
REPLAY_DIR = ROOT / "evidence" / "modelverse-live"
REPLAYS = {
    1: ("approved.json", "approved-irys.json"),
    2: ("revised.json", "revised-irys.json"),
}


INTEGRITY_MANIFEST_VERSION = "2.0"


def _requires_custody(run) -> bool:
    policy = run.get("custody_policy")
    if policy == "required":
        return True
    if policy == "offline_advisory" or policy == "not_required":
        return False
    mode = run.get("effective_mode") or run.get("mode")
    return mode in VERIFIED_MODES or run.get("mode") in VERIFIED_MODES


def decision_class(run) -> str:
    """E01/E-R5-12: Truth table classifying runs across lifecycle, verification, custody & review."""
    status = run.get("status")
    review = run.get("review") or {}
    decision = run.get("decision") or {}
    if status in {"queued", "running", "waiting", "cancelled", "failed"}:
        return "not_verified"
    if (run.get("error") or {}).get("code") == "irys_pending" or (
        status == "partial" and (run.get("irys") or {}).get("status") == "pending"
    ):
        return "awaiting_persistence"
    if status == "partial":
        return "not_verified"
    if status == "blocked" or decision.get("verdict") == "blocked":
        return "blocked"
    if review.get("decision") == "approve" and status == "completed":
        return "human_approved"
    if not decision or not decision.get("verdict"):
        return "not_verified"
    mode = run.get("mode")
    eff = run.get("effective_mode") or mode
    if status not in {"awaiting_review", "completed"}:
        return "not_verified"
    if mode == "adaptive" and eff != "verified" and not (run.get("invocations") or []):
        return "deterministically_verified"
    if mode in VERIFIED_MODES or eff in VERIFIED_MODES or mode == "adaptive":
        return "model_assisted_verified"
    return "unverified_baseline"


def _corpus_manifest_for(sources: list[dict]) -> list[dict]:
    return [
        {
            "id": source["id"],
            "hash": source.get("hash"),
            "title": source.get("title"),
            "kind": source.get("kind"),
            "origin": source.get("origin"),
            "origin_basis": source.get("origin_basis"),
            "identifier": source.get("identifier"),
            "access": source.get("access"),
            "document_sha256": source.get("document_sha256"),
            "pdf_page_starts": source.get("pdf_page_starts") or [],
            "pdf_tables_digest": digest(source.get("pdf_tables") or []),
            "passage_set_digest": digest(source.get("passages") or []),
        }
        for source in sources
    ]


def build_integrity_manifest(run) -> dict:
    """E09/E-R5-05: Versioned integrity manifest binding request, sources, passages, all artifacts, decision & review."""
    artifacts = run.get("artifacts") or {}
    digests = run.get("artifact_digests") or {}
    return {
        "manifest_version": INTEGRITY_MANIFEST_VERSION,
        "run_id": run.get("id"),
        "version": run.get("version"),
        "mode": run.get("mode"),
        "requested_mode": run.get("requested_mode") or run.get("mode"),
        "effective_mode": run.get("effective_mode") or run.get("mode"),
        "custody_policy": run.get("custody_policy") or ("required" if _requires_custody(run) else "not_required"),
        "brief_digest": (run.get("brief") or {}).get("digest"),
        "corpus_full_digest": (run.get("brief") or {}).get("corpus_full_digest") or digest(_corpus_manifest_for(run.get("sources") or [])),
        "source_hashes": {s["id"]: s.get("hash") for s in (run.get("sources") or []) if s.get("id")},
        "artifact_digests": {k: digests.get(k) for k in sorted(set(artifacts) | set(digests))},
        "decision_digest": (run.get("decision") or {}).get("digest"),
        "review_dossier_digest": (run.get("review") or {}).get("dossier_digest"),
        "irys_status": (run.get("irys") or {}).get("status"),
    }


def verify_artifact_integrity(run):
    artifacts = run.get("artifacts") or {}
    digests = run.get("artifact_digests") or {}
    for name, expected in digests.items():
        if name not in artifacts or digest(artifacts[name]) != expected:
            return False
    for name, value in artifacts.items():
        if name not in digests or digest(value) != digests[name]:
            return False
    return True


def verify_integrity_manifest(run, manifest: dict | None = None) -> tuple[bool, list[str]]:
    """E09/E-R5-05: Strictly validate request closure, source/passage hashes, ALL artifacts & digests."""
    errors: list[str] = []
    mode = run.get("mode")
    if mode not in (*VERIFIED_MODES, "adaptive"):
        return True, errors
    artifacts = run.get("artifacts") or {}
    digests = run.get("artifact_digests") or {}
    mandatory = {"verification", "decision"}
    if mode == "adaptive":
        mandatory.add("routing_trace")
    for req in sorted(mandatory):
        if req not in artifacts:
            errors.append(f"missing_artifact:{req}")
        elif req not in digests:
            errors.append(f"missing_digest:{req}")
        elif digest(artifacts[req]) != digests[req]:
            errors.append(f"digest_mismatch:{req}")
    # E-R5-05: Check ALL nonmandatory/optional artifacts too (openings, reviews, revisions, research, independence)!
    for name in sorted(set(artifacts) | set(digests)):
        if name in mandatory:
            continue
        if name not in artifacts:
            errors.append(f"missing_artifact:{name}")
        elif name not in digests:
            errors.append(f"missing_digest:{name}")
        elif digest(artifacts[name]) != digests[name]:
            errors.append(f"digest_mismatch:{name}")
    # Verify actual source bytes & passage sets whenever present on the run
    for src in run.get("sources") or []:
        if "text" in src and src.get("hash") is not None:
            if sha256(src["text"].encode("utf-8")).hexdigest() != src.get("hash"):
                errors.append(f"source_hash_mismatch:{src.get('id', '?')}")
        if src.get("access") == "full" and src.get("text", "").strip() and not (src.get("passages") or []):
            errors.append(f"missing_passages:{src.get('id', '?')}")
        for passage in src.get("passages") or []:
            if sha256(passage["excerpt"].encode("utf-8")).hexdigest() != passage.get("hash"):
                errors.append(f"passage_hash_mismatch:{src.get('id', '?')}:{passage.get('locator', '?')}")
    # Check manifest bindings if supplied
    if manifest is not None:
        if manifest.get("manifest_version") != INTEGRITY_MANIFEST_VERSION:
            errors.append("unsupported_manifest_version")
        if manifest.get("run_id") != run.get("id") or manifest.get("version") != run.get("version"):
            errors.append("manifest_identity_mismatch")
        if manifest.get("decision_digest") != (run.get("decision") or {}).get("digest"):
            errors.append("manifest_decision_digest_mismatch")
        if manifest.get("brief_digest") != (run.get("brief") or {}).get("digest"):
            errors.append("manifest_brief_digest_mismatch")
        if "source_hashes" in manifest:
            actual_sh = {s["id"]: s.get("hash") for s in (run.get("sources") or []) if s.get("id")}
            if manifest.get("source_hashes") != actual_sh:
                errors.append("manifest_source_hashes_mismatch")
        if "artifact_digests" in manifest:
            if manifest.get("artifact_digests") != {k: digests.get(k) for k in sorted(set(artifacts) | set(digests))}:
                errors.append("manifest_artifact_digests_mismatch")
        if "mode" in manifest and manifest.get("mode") != run.get("mode"):
            errors.append("manifest_mode_mismatch")
        if "irys_status" in manifest and manifest.get("irys_status") != (run.get("irys") or {}).get("status"):
            errors.append("manifest_irys_status_mismatch")
        if "review_dossier_digest" in manifest and manifest.get("review_dossier_digest") != (run.get("review") or {}).get("dossier_digest"):
            errors.append("manifest_review_digest_mismatch")
    review = run.get("review")
    if review and run.get("decision"):
        if review.get("dossier_digest") != run["decision"].get("digest"):
            errors.append("review_digest_mismatch")
    # Also verify brief canonical closure against request if present
    req = run.get("request")
    brief = run.get("brief") or {}
    if isinstance(req, dict) and brief:
        if "constraints" in brief and brief.get("constraints") != req.get("constraints"):
            errors.append("request_constraints_mismatch")
        if "structured_evidence" in brief and brief.get("structured_evidence") != (req.get("structured_evidence") or []):
            errors.append("request_structured_mismatch")
        if "corpus_full_digest" in brief and brief.get("corpus_full_digest") != digest(_corpus_manifest_for(run.get("sources") or [])):
            errors.append("corpus_full_digest_mismatch")
    return len(errors) == 0, errors


def verify_record_consistency(run):
    mode = run.get("mode")
    if mode not in (*VERIFIED_MODES, "adaptive"):
        return True
    brief = run.get("brief") or {}
    req = run.get("request") or {}
    sources = run.get("sources") or []
    req_sources = req.get("sources") or []
    if not brief.get("digest"):
        return False
    if digest({k: v for k, v in brief.items() if k != "digest"}) != brief["digest"]:
        return False
    if brief.get("candidates") != req.get("candidates"):
        return False
    if "constraints" in brief and brief.get("constraints") != req.get("constraints"):
        return False
    if "structured_evidence" in brief and brief.get("structured_evidence") != (req.get("structured_evidence") or []):
        return False
    expected_corpus = [{"id": s["id"], "hash": s["hash"]} for s in sources]
    if brief.get("corpus") != expected_corpus:
        return False
    if "corpus_full_digest" in brief and brief.get("corpus_full_digest") != digest(_corpus_manifest_for(sources)):
        return False
    if len(sources) != len(req_sources):
        return False
    for src, orig in zip(sources, req_sources):
        if sha256(src["text"].encode("utf-8")).hexdigest() != src.get("hash"):
            return False
        if src.get("text") != orig.get("text"):
            return False
        for field in ("title", "kind", "origin", "origin_basis", "identifier"):
            if orig.get(field) is not None and src.get(field) != orig.get(field):
                return False
        if src.get("access") == "full" and src.get("text", "").strip() and not (src.get("passages") or []):
            return False
        for passage in src.get("passages") or []:
            if sha256(passage["excerpt"].encode("utf-8")).hexdigest() != passage.get("hash"):
                return False
            if passage["excerpt"] not in src["text"]:
                return False
    ok_manifest, _ = verify_integrity_manifest(run)
    if not ok_manifest:
        return False
    artifacts = run.get("artifacts") or {}
    decision = run.get("decision") or {}
    if decision != artifacts.get("decision"):
        return False
    if not decision.get("digest") or digest({k: v for k, v in decision.items() if k != "digest"}) != decision["digest"]:
        return False
    if run.get("verdict") != decision.get("verdict") or run.get("verdict") == "blocked":
        return False
    # E-R5-01/E-R5-02: Require synced Irys receipt whenever custody_policy == 'required' (incl. adaptive!)
    if _requires_custody(run) and (run.get("irys") or {}).get("status") != "synced":
        return False
    return True


def load_validated_replays(replay_dir: Path):
    required = (
        "original.json", "approved.json", "revised.json",
        "living-decision.json", "original-irys.json",
        "approved-irys.json", "revised-irys.json",
    )
    loaded = {}
    try:
        for name in required:
            path = replay_dir / name
            if not path.is_file():
                raise ValueError(f"Missing {name}")
            loaded[name] = json.loads(path.read_bytes())
        initial = loaded["original.json"]
        approved = loaded["approved.json"]
        revised = loaded["revised.json"]
        proof = loaded["living-decision.json"]
        orig_board = loaded["original-irys.json"]
        parent_board = loaded["approved-irys.json"]
        child_board = loaded["revised-irys.json"]
        checks = (
            all(r.get("request", {}).get("synthetic") for r in (initial, approved, revised)),
            initial["id"] == approved["id"] == proof["parent"],
            revised["parent_id"] == approved["id"] == proof["parent"],
            revised["id"] == proof["child"],
            approved.get("superseded_by") == revised["id"],
            (approved["version"], revised["version"]) == (1, 2),
            initial["decision"]["digest"] == approved["decision"]["digest"] == approved["review"]["dossier_digest"],
            approved["review"]["version"] == 1 and approved["review"]["decision"] == "approve",
            revised["review"] is None and revised["decision"]["verdict"] == proof["child_verdict"] == "blocked",
            orig_board["board_id"] == initial["irys"]["board_id"],
            orig_board["revision"] == initial["irys"]["revision"],
            orig_board["sha256"] == initial["irys"]["packet_id"],
            parent_board["board_id"] == approved["irys"]["board_id"] == proof["reconciliation"]["parent_board_id"],
            parent_board["revision"] == proof["reconciliation"]["revision"],
            parent_board["sha256"] == proof["reconciliation"]["packet_id"],
            approved["irys"]["revision"] == proof["approval_revision"],
            child_board["board_id"] == revised["irys"]["board_id"] == proof["reconciliation"]["child_board_id"],
            child_board["revision"] == revised["irys"]["revision"] == proof["child_revision"],
            child_board["sha256"] == revised["irys"]["packet_id"] == proof["child_packet"],
        )
        if not all(checks):
            raise ValueError("Replay cross-capture check failed")
        for record in (approved, revised):
            for source in record["sources"]:
                if sha256(source["text"].encode("utf-8")).hexdigest() != source["hash"]:
                    raise ValueError("Replay source hash mismatch")
                for passage in source["passages"]:
                    if sha256(passage["excerpt"].encode("utf-8")).hexdigest() != passage["hash"]:
                        raise ValueError("Replay passage hash mismatch")
        return loaded
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, f"Recorded archive failed integrity verification: {exc}") from None


def create_app(data_dir=None, providers=None, blackboard=None):
    data_dir = Path(data_dir or os.environ.get("MODELVERSE_DATA_DIR") or os.environ.get("DISSENTRA_DATA_DIR") or ROOT / ".dissentra" / "data")
    store = Store(data_dir)
    providers = providers or Providers(ROOT)
    blackboard = blackboard or Blackboard(data_dir)
    runner = Runner(store, providers, blackboard)
    discovery = asyncio.Lock()
    pdf_parser = asyncio.Lock()
    review_jobs = set()
    run_locks: dict[str, asyncio.Lock] = {}
    discovery_enabled = os.environ.get("MODELVERSE_DISCOVERY", "true").lower() in {"true", "1", "yes"}

    def get_run_lock(run_id: str) -> asyncio.Lock:
        lock = run_locks.get(run_id)
        if lock is None:
            lock = asyncio.Lock()
            run_locks[run_id] = lock
        return lock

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

    app = FastAPI(title="ModelVerse", version="1.0.0rc5.1", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOOPBACK))
    app.state.store = store
    app.state.runner = runner

    @app.middleware("http")
    async def local_guard(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin:
                try:
                    parts = urlsplit(origin)
                    same_origin = (parts.scheme == request.url.scheme and parts.netloc == request.headers.get("host")
                                   and not (parts.path or parts.query or parts.fragment))
                except ValueError:
                    same_origin = False
                if not same_origin:
                    return JSONResponse({"detail": "Cross-origin writes are not permitted."}, status_code=403)
            media = request.headers.get("content-type", "").split(";")[0]
            if media and media != "application/json":
                return JSONResponse({"detail": "Send JSON request bodies."}, status_code=415)
            limit = (MAX_PDF_BYTES * 4 // 3 + 8192) if request.url.path == "/v1/sources/pdf" else 180_000
            length = request.headers.get("content-length")
            if length and (len(length) > 11 or not length.isascii() or not length.isdecimal() or int(length) > limit):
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
            "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; "
            "img-src 'self' data:; media-src 'self'; "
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
        return {**{key: item for key, item in run.items() if key not in ("checkpoints", "cancel_requested")},
                "decision_class": decision_class(run),
                "integrity_manifest_version": INTEGRITY_MANIFEST_VERSION,
                "retry_uncertain_required": unresolved_metering(run)}

    def unresolved_metering(run):
        return any(row.get("reservation_id") and row.get("status") == "unknown"
                   and row["key"] not in run["checkpoints"] for row in run["invocations"])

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
        return {"routes": providers.list(), "irys": await blackboard.inspect(), "usage": runner.usage.summary(),
                "optional": {"AO": "unavailable", "retrieval": "Crossref bibliographic discovery" if discovery_enabled else "disabled", "OmniRoute":
                "configured" if any(row["id"] == "omniroute" for row in providers.list()) else "unavailable"}}

    @app.post("/v1/connections/{slot}/test")
    async def connection_test(slot: str, spec: ConnectionInput):
        if not spec.consent:
            raise HTTPException(400, "Confirm permission for a remote inference test.")
        try:
            providers.admit(slot, False)
            async with runner.capacity:
                result = await providers.invoke(slot, 'Return exactly one JSON object {"status":"ok"}.',
                                                {"probe": "ModelVerse connection test"}, 128, 25)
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

    @app.get("/v1/runs/{run_id}/outbox")
    async def run_outbox(run_id: str):
        find(run_id)
        return {"operations": store.list_outbox(run_id=run_id)}

    @app.get("/v1/runs/{run_id}/manifest")
    async def run_manifest(run_id: str):
        run = find(run_id)
        manifest = build_integrity_manifest(run)
        ok, errs = verify_integrity_manifest(run, manifest)
        return {"manifest": manifest, "valid": ok, "errors": errs}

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
        uncertain = unresolved_metering(run)
        if uncertain and not (amendment and amendment.retry_uncertain):
            raise HTTPException(409, "A prior metered request has an unknown outcome. Explicitly authorize retry before another dispatch.")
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
            run["persistence_only"] = True
        if not verify_artifact_integrity(run):
            raise HTTPException(409, "A saved artifact checkpoint no longer matches its recorded digest.")
        run.update(status="queued", error=None, cancel_requested=False)
        if uncertain:
            event(run, run["phase"], "The operator authorized retry of an unresolved metered request. Prior credit reservations remain held.")
        event(run, run["phase"], "Resume requested. Completed calls remain checkpointed.")
        store.save(run)
        runner.start(run)
        return present(run)

    @app.post("/v1/runs/{run_id}/review")
    async def review(run_id: str, spec: ReviewInput):
        # F04: serialize in-process AND enforce transactional SQLite CAS generation across processes!
        async with get_run_lock(run_id):
            run, expected_gen = store.get_with_generation(run_id)
            if run is None:
                raise HTTPException(404, "Investigation not found.")
            existing = run["review"]
            if existing and all(existing[key] == value for key, value in spec.model_dump().items()):
                return present(run)
            if existing or run["version"] != spec.version or run["superseded_by"] or not run["decision"]:
                raise HTTPException(409, "Review needs the current, unreviewed dossier version.")
            if run["status"] not in {"blocked", "awaiting_review"}:
                raise HTTPException(409, "The dossier is awaiting an execution or persistence checkpoint.")
            if spec.decision == "approve" and run["status"] != "awaiting_review":
                raise HTTPException(409, "A blocked dossier cannot be approved.")
            if spec.decision == "approve" and run["mode"] in (*VERIFIED_MODES, "adaptive"):
                if not verify_record_consistency(run):
                    raise HTTPException(409, "Verified dossier records are inconsistent and cannot be approved.")
                if _requires_custody(run) and hasattr(blackboard, "snapshot"):
                    try:
                        live_snap = await blackboard.snapshot(run_id)
                    except Exception:
                        raise HTTPException(409, "Unable to verify live Blackboard custody before approval.") from None
                    if not live_snap:
                        raise HTTPException(409, "Live Blackboard custody snapshot unavailable.")
                    if live_snap.get("blackboard_id") != run["irys"].get("board_id"):
                        raise HTTPException(409, "Blackboard identity mismatch.")
                    records = (live_snap.get("snapshot") or {}).get("records") or []
                    decision_records = [r for r in records if r.get("type") == "decision"]
                    # E05/E-R5-07: fail closed if the expected decision custody record is missing or duplicated!
                    if not decision_records:
                        raise HTTPException(409, "Expected decision custody record is absent on Blackboard.")
                    if len(decision_records) != 1:
                        raise HTTPException(409, "Ambiguous duplicate decision custody records on Blackboard.")
                    if any(r.get("status") != "active" for r in decision_records):
                        raise HTTPException(409, "Decision custody has been reopened or changed on Blackboard.")
                    rec = decision_records[0]
                    parsed_digest = rec.get("dossier_digest")
                    if not parsed_digest and isinstance(rec.get("content"), str):
                        try:
                            parsed_body = json.loads(rec["content"])
                            if isinstance(parsed_body, dict):
                                parsed_digest = parsed_body.get("digest")
                                # Also verify internal content digest matches recomputed canonical body (W7 catch!)
                                if parsed_digest and digest({k: v for k, v in parsed_body.items() if k != "digest"}) != parsed_digest:
                                    raise HTTPException(409, "Blackboard decision content digest failed recomputation.")
                        except ValueError:
                            raise HTTPException(409, "Blackboard decision record content is invalid JSON.") from None
                    elif not parsed_digest and isinstance(rec.get("content"), dict):
                        parsed_digest = rec["content"].get("digest")
                    if parsed_digest != run["decision"]["digest"]:
                        raise HTTPException(409, "Blackboard decision digest does not match local dossier.")
            decision_digest = run["decision"]["digest"]
            run["review"] = {**spec.model_dump(), "time": now(), "dossier_digest": decision_digest}
            run["status"] = "completed"
            event(run, "decision", f"Recorded advisory review: {spec.decision}.")
            op_id = None
            if _requires_custody(run):
                outbox_key = digest(run["review"])
                op_id = f"review:{run_id}:v{run['version']}:{outbox_key[:16]}"
                run["irys"]["status"] = "pending"
                run["irys"]["outbox_key"] = outbox_key
                run["status"] = "partial"
                run["error"] = {"code": "irys_pending", "message": "Advisory review saved. Blackboard acknowledgement pending."}
                # E06: Atomic SQLite CAS commit of run state AND durable outbox entry together!
                expected_gen = store.save_with_outbox_if_generation(
                    run, expected_gen,
                    {"op_id": op_id, "op_type": "review_sync", "payload_digest": outbox_key},
                    require_unreviewed=True,
                    require_unsuperseded=True,
                    expected_decision_digest=decision_digest,
                )
                review_jobs.add(run_id)
                try:
                    async with asyncio.timeout(90):
                        receipt = await blackboard.sync(run)
                        if "parent_reconciliation" in run["irys"]:
                            receipt["parent_reconciliation"] = run["irys"]["parent_reconciliation"]
                        run["irys"] = receipt
                except Exception as exc:
                    err_code = getattr(exc, "code", type(exc).__name__)
                    run["irys"]["error"] = err_code
                    store.update_outbox(op_id, "pending", err_code)
                    store.save_if_generation(run, expected_gen)
                else:
                    if run["irys"].get("status") == "synced":
                        run.update(status="completed", error=None)
                        # E-R5-10: Atomically update BOTH outbox state AND run state in ONE SQLite tx!
                        store.ack_outbox_and_save_if_generation(run, expected_gen, op_id, "synced", None)
                    else:
                        store.update_outbox(op_id, "pending", "irys_unacknowledged")
                        store.save_if_generation(run, expected_gen)
                finally:
                    review_jobs.discard(run_id)
            else:
                store.save_if_generation(
                    run, expected_gen,
                    require_unreviewed=True,
                    require_unsuperseded=True,
                    expected_decision_digest=decision_digest,
                )
            return present(run)

    @app.get("/v1/runtime/routes")
    async def runtime_routes():
        """RC5.3: Redacted status matrix for the isolated product runtime plane."""
        from .runtime_providers import FreeRuntimeRegistry, RuntimeQuotaStore
        reg = FreeRuntimeRegistry(ROOT, quota_store=RuntimeQuotaStore(store))
        return {
            "profile": reg.profile,
            "free_routes_zero_cost_enforced": True,
            "allow_paid_fallback": False,
            "gemini_paid_grounding_allowed": False,
            "openrouter_paid_fallback_allowed": False,
            "adaption_metered_authorized": True,
            "adaption_limits": reg.adaption_limits(),
            "routes": reg.status_matrix(),
        }

    @app.get("/v1/runtime/sample")
    async def runtime_sample():
        """RC5.3: Curated bounded synthetic dossier schema for live-sample mode."""
        return {
            "id": "sample-procurement-v1",
            "title": "Curated 3-vendor procurement sample",
            "synthetic": True,
            "note": "Fixed server-side synthetic corpus for safe free-runtime demonstration.",
            "constraints": [
                {"metric": "cost", "op": "<=", "value": 100, "unit": "USD"},
            ],
            "candidates": ["VendorA", "VendorB"],
        }

    @app.post("/v1/runs/{run_id}/revise", status_code=202)
    async def revise(run_id: str, spec: RevisionInput):
        # F04 / N04: serialize with review AND block revision while parent has pending Irys sync!
        async with get_run_lock(run_id):
            parent = find(run_id)
            if parent["version"] != spec.version or parent["status"] in ACTIVE or run_id in review_jobs:
                raise HTTPException(409, "Wait for the current execution checkpoint before revising.")
            if (parent.get("irys") or {}).get("status") == "pending" or store.list_outbox(run_id=run_id, state="pending"):
                raise HTTPException(409, "Complete pending Blackboard acknowledgement for the parent version before revising.")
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

    def load_replay(version):
        pair = REPLAYS.get(version)
        if pair is None:
            raise HTTPException(404, "Recorded version not found.")
        loaded = load_validated_replays(REPLAY_DIR)
        return loaded[pair[0]], loaded[pair[1]], loaded["living-decision.json"]

    @app.get("/v1/replay")
    async def get_replay(version: int = 1):
        body, _, _ = load_replay(version)
        return {**body, "replay": True, "replay_origin": "Recorded synthetic procurement from live ModelVerse qualification"}

    @app.get("/v1/replay/export")
    async def replay_export(version: int = 1, format: str = "json"):
        dossier_data, irys_data, proof = load_replay(version)
        body = {**dossier_data, "replay": True}
        if format not in {"json", "md", "html", "irys"}:
            raise HTTPException(400, "Use json, md, html, or irys.")
        extension = "json" if format == "irys" else format
        headers = {"Content-Disposition": f'attachment; filename="modelverse-replay-v{version}.{extension}"'}
        if format == "html":
            return HTMLResponse(rendered_html(body), headers=headers)
        if format == "md":
            return PlainTextResponse(rendered_markdown(body), headers=headers)
        if format == "irys":
            payload = {**irys_data, "replay": True}
            if version == 1:
                payload["replay_binding"] = {
                    "capture": "after_reopening",
                    "dossier_revision": dossier_data["irys"]["revision"],
                    "export_revision": irys_data["revision"],
                    "reopened_decisions": proof["reconciliation"]["reopened_decisions"],
                }
            return JSONResponse(payload, headers=headers)
        return JSONResponse(body, headers=headers)

    @app.post("/v1/research/search")
    async def discover(spec: SearchInput):
        if not discovery_enabled:
            raise HTTPException(503, "Remote discovery is disabled for this workspace.")
        if not spec.consent:
            raise HTTPException(400, "Confirm permission to send this bibliographic query to Crossref.")
        if discovery.locked():
            raise HTTPException(429, "A bibliographic search is already running.")
        async with discovery:
            try:
                return await crossref(spec.query)
            except RetrievalError as exc:
                raise HTTPException(424, str(exc)) from None

    @app.post("/v1/sources/pdf", response_model=Source)
    async def import_pdf(spec: PdfInput):
        if pdf_parser.locked():
            raise HTTPException(429, "A PDF extraction is already running.")
        try:
            data = base64.b64decode(spec.data_base64, validate=True)
        except (ValueError, binascii.Error):
            raise HTTPException(422, "Send a valid base64-encoded PDF.") from None
        async with pdf_parser:
            try:
                extracted = await parse_pdf_upload(data, spec.filename)
            except IngestionError as exc:
                raise HTTPException(exc.status_code, str(exc)) from None
        if hasattr(providers, "contains_secret") and providers.contains_secret(extracted["text"]):
            raise HTTPException(422, "Remove configured credentials from the document.")
        return extracted

    @app.get("/v1/sources/web")
    async def vetted_sources():
        return {"enabled": discovery_enabled, "sources": [
            {"url": url, "title": title} for url, title in VETTED_SOURCES.items()
        ] if discovery_enabled else []}

    @app.post("/v1/sources/web", response_model=Source)
    async def import_web(spec: WebInput):
        if not discovery_enabled:
            raise HTTPException(503, "Remote discovery is disabled for this workspace.")
        if discovery.locked():
            raise HTTPException(429, "A remote discovery request is already running.")
        async with discovery:
            try:
                return await fetch_vetted_source(spec.url, consent=spec.consent)
            except IngestionError as exc:
                raise HTTPException(exc.status_code, str(exc)) from None

    @app.get("/v1/skills")
    async def skills():
        return {"skills": registry()}

    @app.get("/v1/evaluation")
    async def evaluation():
        archive = ROOT / "evidence"
        current = archive / "modelverse-live" / "comparison.json"
        comparison = current if current.is_file() else archive / "benchmark.json"
        controlled = archive / "modelverse-quorum-benchmark.json"
        data = json.loads(comparison.read_bytes()) if comparison.is_file() else {"cases": [], "results": []}
        if controlled.is_file():
            data["deterministic"] = json.loads(controlled.read_bytes())
        return data

    @app.get("/v1/runs/{run_id}/export")
    async def export(run_id: str, format: str = "json"):
        run = present(find(run_id))
        headers = {"Content-Disposition": f'attachment; filename="modelverse-{run_id}.{format}"'}
        if format == "json":
            return JSONResponse(run, headers=headers)
        if format == "irys":
            if run["irys"]["status"] != "synced":
                raise HTTPException(409, "Blackboard has not acknowledged this dossier.")
            return JSONResponse(await blackboard.export(run_id), headers={**headers, "Content-Disposition":
                                f'attachment; filename="modelverse-irys-{run_id}.json"'})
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
