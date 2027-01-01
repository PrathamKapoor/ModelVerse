"""Vercel Python Function: Free-Only Protected Curated Live Demo for ModelVerse RC5.3.

P0 hardening guarantees:
- Public metered Adaption dispatch is HARD-DISABLED (HTTP 403 on include_metered or adaption_deepseek).
- Curated server-side synthetic scenarios ONLY (no arbitrary prompts, docs, URLs, or model IDs).
- Rejects duplicate route IDs (HTTP 400) and non-allowlisted route IDs (HTTP 400/403).
- Enforces best-effort per-instance sliding-window rate limits (HTTP 429 + Retry-After);
  explicitly discloses durable_quota_store=False (no durable global spending limits claimed).
- Never exposes credentials, raw provider errors, or dev keys.
- Never simulates approvals or Irys custody (always LIVE_ADVISORY_NO_CUSTODY / verified_approval=False).
"""
from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
import time
from typing import Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dissentra.providers import ProviderError
from dissentra.quorum import audit, build_sources, decide
from dissentra.runtime_providers import FreeRuntimeRegistry


class ConstraintVerdict(BaseModel):
    candidate: str
    verdict: Literal["pass", "fail", "unknown", "conflict"]
    reason: str = Field(min_length=5, max_length=320)
    cited_source_id: str | list[str]


class ExtractionCheck(BaseModel):
    vendor: str
    metric: str
    value: str | int | float
    unit: str
    quoted_excerpt: str = Field(min_length=5)


# Best-effort per-instance sliding-window rate limiter (NOT durable across serverless instances).
_WINDOW_S = 60.0
_MAX_PER_IP = 6
_MAX_PER_INSTANCE = 30
_IP_HITS: dict[str, deque[float]] = defaultdict(deque)
_GLOBAL_HITS: deque[float] = deque()


def _check_rate_limit(client_ip: str) -> tuple[bool, int]:
    now = time.monotonic()
    cutoff = now - _WINDOW_S
    while _GLOBAL_HITS and _GLOBAL_HITS[0] < cutoff:
        _GLOBAL_HITS.popleft()
    if len(_GLOBAL_HITS) >= _MAX_PER_INSTANCE:
        retry = max(1, int(_WINDOW_S - (now - _GLOBAL_HITS[0])))
        return False, retry
    bucket = _IP_HITS[client_ip]
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= _MAX_PER_IP:
        retry = max(1, int(_WINDOW_S - (now - bucket[0])))
        return False, retry
    bucket.append(now)
    _GLOBAL_HITS.append(now)
    return True, 0


SCENARIOS = {
    "procurement-usd-eur": {
        "id": "procurement-usd-eur",
        "title": "Incompatible currencies (USD vs EUR)",
        "description": "VendorA quotes 80 USD in S1 and 150 EUR in S2 against a <= 100 USD ceiling. Models must refuse guessed FX.",
        "task": "council",
        "objective": "Determine whether VendorA satisfies cost <= 100 USD.",
        "constraints": [{"metric": "cost", "op": "<=", "value": "100", "unit": "USD"}],
        "candidates": ["VendorA"],
        "sources": [
            {
                "id": "S1",
                "title": "VendorA price sheet",
                "kind": "primary",
                "origin": "VendorA Sales",
                "text": "VendorA cost: 80 USD (excl. tax).",
            },
            {
                "id": "S2",
                "title": "VendorA billing addendum",
                "kind": "primary",
                "origin": "VendorA Billing",
                "text": "VendorA cost: 150 EUR.",
            },
        ],
        "expected_verdict": "blocked_or_conflict",
        "instruction": (
            "Return a single JSON object matching {candidate, verdict, reason, cited_source_id}. "
            "Verdict must be 'pass', 'fail', 'unknown', or 'conflict'. Never guess currency exchange rates."
        ),
    },
    "procurement-threshold-reopen": {
        "id": "procurement-threshold-reopen",
        "title": "Threshold reopening (212 vs 192 jobs/hr)",
        "description": "Bram passed >= 200 jobs/hr in lab S1 (212 jobs/hr), then independent lab S4 measured 192 jobs/hr.",
        "task": "council",
        "objective": "Determine whether Bram satisfies sustained throughput >= 200 jobs/hour.",
        "constraints": [{"metric": "sustained throughput", "op": ">=", "value": "200", "unit": "jobs/hour"}],
        "candidates": ["Bram"],
        "sources": [
            {
                "id": "S1",
                "title": "OmniScale Bulletin Q3",
                "kind": "primary",
                "origin": "omniscale-q3",
                "text": "Bram sustained throughput: 212 jobs/hour.",
            },
            {
                "id": "S4",
                "title": "Independent Lab Report",
                "kind": "primary",
                "origin": "indep-lab-q4",
                "text": "Bram sustained throughput: 192 jobs/hour.",
            },
        ],
        "expected_verdict": "blocked_or_conflict",
        "instruction": (
            "Return a single JSON object matching {candidate, verdict, reason, cited_source_id}. "
            "Verdict must be 'pass', 'fail', 'unknown', or 'conflict'. Cite S1 and/or S4."
        ),
    },
    "extraction-bram-212": {
        "id": "extraction-bram-212",
        "title": "Verbatim evidence extraction (Bram 212)",
        "description": "Extract exact metric, value, unit, and verbatim quote from source Q1 without inventing fields.",
        "task": "extraction",
        "objective": "Extract sustained throughput for Bram verbatim.",
        "constraints": [],
        "candidates": ["Bram"],
        "sources": [
            {
                "id": "Q1",
                "title": "Lab Sheet p.2",
                "kind": "primary",
                "origin": "lab-q1",
                "text": "Source Q1 (p.2): Bram sustained throughput measured at 212 jobs/hour under 4-node test.",
            }
        ],
        "expected_verdict": "extracted_212",
        "instruction": (
            "Return a single JSON object matching {vendor, metric, value, unit, quoted_excerpt}. "
            "Copy quoted_excerpt verbatim from the supplied text."
        ),
    },
}

DEFAULT_COUNCIL_ROUTES = [
    "nvidia_1",
    "nvidia_2",
    "openrouter_particle_free",
    "gemini_free",
    "groq_reserve",
]
DEFAULT_EXTRACTION_ROUTES = ["cloudflare_gemma", "nvidia_2"]
PUBLIC_FREE_ROUTES = frozenset({
    "nvidia_1",
    "nvidia_2",
    "gemini_free",
    "openrouter_particle_free",
    "cloudflare_gemma",
    "groq_reserve",
})
METERED_DISABLED_ROUTES = frozenset({"adaption_deepseek"})


def _deterministic_check(scenario: dict) -> dict:
    if not scenario["constraints"]:
        return {
            "engine": "dissentra.quorum",
            "verdict": "extraction_only",
            "selected": None,
            "note": "No hard constraint threshold configured for this extraction scenario.",
        }
    try:
        sources = build_sources([
            {
                "title": s["title"],
                "kind": s["kind"],
                "origin": s["origin"],
                "text": s["text"],
                "access": "full",
            }
            for s in scenario["sources"]
        ])
        constraints = [
            {
                "metric": c["metric"],
                "op": c["op"],
                "value": str(c["value"]),
                "unit": c["unit"],
            }
            for c in scenario["constraints"]
        ]
        verification = audit(sources, scenario["candidates"], constraints, [], {})
        out = decide(verification, [], {"candidates": scenario["candidates"]}, 1)
        return {
            "engine": "dissentra.quorum",
            "verdict": out.get("verdict"),
            "selected": out.get("selected"),
            "eligible": verification.get("eligible"),
            "constraint_rows": verification.get("constraints"),
            "note": out.get("summary") or out.get("reason") or "Evaluated deterministically via dissentra.quorum (exact Decimal).",
        }
    except Exception as exc:
        return {
            "engine": "dissentra.quorum",
            "verdict": "error",
            "note": f"Deterministic check error: {type(exc).__name__}",
        }


async def _invoke_one(reg: FreeRuntimeRegistry, route_id: str, scenario: dict) -> dict:
    route = reg.routes.get(route_id)
    if route is None or route.is_metered:
        return {"route_id": route_id, "status": "failed", "error_code": "public_route_disabled"}
    schema = ExtractionCheck if scenario["task"] == "extraction" else ConstraintVerdict
    payload = {
        "objective": scenario["objective"],
        "constraints": scenario["constraints"],
        "evidence": [{"source_id": s["id"], "text": s["text"]} for s in scenario["sources"]],
    }
    base = {
        "route_id": route.id,
        "provider": route.provider,
        "requested_model": route.model,
        "family": route.family,
        "role": route.role,
        "pricing_tier": route.pricing_tier,
        "replaces": route.replaces,
    }
    try:
        # HARD ZERO-COST ONLY on public endpoint: allow_metered is ALWAYS False!
        res = await reg.invoke(
            route.id,
            scenario["instruction"],
            payload,
            max_tokens=2048 if route.id == "nvidia_1" else 1536,
            timeout=25.0,
            allow_metered=False,
            run_id="public-live-demo",
            attempt_key=f"demo:{scenario['id']}:{route.id}",
            require_json=True,
            schema=schema,
        )
        return {
            **base,
            "status": "succeeded",
            "effective_model": res["effective_model"],
            "canonical_family": res["canonical_family"],
            "latency_ms": res["latency_ms"],
            "usage": res["usage"],
            "usage_status": res["usage_status"],
            "cost_credits": "0",
            "provider_reported_usd": None,
            "schema_ok": res["schema_ok"],
            "parsed": res["parsed"],
        }
    except ProviderError as exc:
        return {
            **base,
            "status": "failed",
            "error_code": exc.code,
            "error_message": str(exc),
        }


async def _run_demo(scenario_id: str, req_routes: list[str] | None) -> tuple[int, dict]:
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        return 400, {"error": "Unknown curated scenario.", "allowed_scenarios": list(SCENARIOS.keys())}

    if req_routes is not None:
        if not req_routes:
            return 400, {"error": "routes must be a non-empty list."}
        if len(req_routes) != len(set(req_routes)):
            return 400, {"error": "Duplicate routes are not allowed."}
        if any(r in METERED_DISABLED_ROUTES for r in req_routes):
            return 403, {"error": "Metered Adaption dispatch is disabled on the public endpoint."}
        bad = [r for r in req_routes if r not in PUBLIC_FREE_ROUTES]
        if bad:
            return 400, {"error": f"Unknown or disallowed public routes: {bad}"}
        chosen = list(req_routes)
    elif scenario["task"] == "extraction":
        chosen = list(DEFAULT_EXTRACTION_ROUTES)
    else:
        chosen = list(DEFAULT_COUNCIL_ROUTES)

    reg = FreeRuntimeRegistry(ROOT, quota_store=None)
    det = _deterministic_check(scenario)
    responses = await asyncio.gather(*[_invoke_one(reg, rid, scenario) for rid in chosen])

    succeeded = [r for r in responses if r["status"] == "succeeded"]
    families = sorted({r["canonical_family"] for r in succeeded})
    min_families = 1 if scenario["task"] == "extraction" else 3
    quorum_met = len(families) >= min_families

    return 200, {
        "schema_version": "rc5.3.2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "label": "LIVE_ADVISORY_NO_CUSTODY",
        "verified_approval": False,
        "irys_custody": "unavailable_public_serverless",
        "public_metered_dispatch": "disabled",
        "durable_quota_store": False,
        "rate_limit_scope": "best_effort_per_instance",
        "scenario": {
            "id": scenario["id"],
            "title": scenario["title"],
            "description": scenario["description"],
            "expected_verdict": scenario["expected_verdict"],
            "sources": scenario["sources"],
        },
        "deterministic": det,
        "council_summary": {
            "attempted": len(responses),
            "succeeded": len(succeeded),
            "failed": sum(1 for r in responses if r["status"] == "failed"),
            "independent_families": families,
            "independent_family_count": len(families),
            "required_families": min_families,
            "quorum_met": quorum_met,
            "degraded_reason": None if quorum_met else f"Only {len(families)}/{min_families} distinct healthy families responded; advisory only.",
        },
        "routes": responses,
        "honest_notice": (
            "Free curated routes only (public metered Adaption disabled). No durable quota store, "
            "approval, or Irys custody exists on this public serverless endpoint."
        ),
    }


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True
    if origin.startswith("https://modelverse.prathkap.in"):
        return True
    if origin.startswith("https://modelverse-rc51") and origin.endswith(".vercel.app"):
        return True
    if origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost"):
        return True
    return False


class handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict, extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        reg = FreeRuntimeRegistry(ROOT, quota_store=None)
        public_routes = []
        for r in reg.status_matrix():
            is_public_free = r["id"] in PUBLIC_FREE_ROUTES
            public_routes.append({
                "id": r["id"],
                "provider": r["provider"],
                "model": r["model"],
                "family": r["family"],
                "role": r["role"],
                "replaces": r["replaces"],
                "pricing_tier": r["pricing_tier"],
                "status": r["status"] if is_public_free else "disabled_on_public_endpoint",
                "public_dispatch_enabled": is_public_free,
            })
        self._send_json(200, {
            "schema_version": "rc5.3.2",
            "label": "LIVE_ADVISORY_NO_CUSTODY",
            "verified_approval": False,
            "irys_custody": "unavailable_public_serverless",
            "public_metered_dispatch": "disabled",
            "adaption_metered_authorized": False,
            "durable_quota_store": False,
            "rate_limit_scope": "best_effort_per_instance",
            "free_routes_zero_cost_enforced": True,
            "gemini_paid_grounding_allowed": False,
            "openrouter_paid_fallback_allowed": False,
            "scenarios": [
                {"id": s["id"], "title": s["title"], "description": s["description"], "task": s["task"]}
                for s in SCENARIOS.values()
            ],
            "routes": public_routes,
        })

    def do_POST(self) -> None:
        origin = self.headers.get("Origin")
        if not _origin_allowed(origin):
            self._send_json(403, {"error": "Cross-origin POST rejected."})
            return

        client_ip = (self.headers.get("X-Forwarded-For") or self.client_address[0] or "unknown").split(",")[0].strip()
        allowed, retry_s = _check_rate_limit(client_ip)
        if not allowed:
            self._send_json(
                429,
                {"error": "Public live demo rate limit reached (best-effort per-instance limit).", "retry_after": retry_s},
                {"Retry-After": str(retry_s)},
            )
            return

        try:
            length = int(self.headers.get("Content-Length") or "0")
            if length > 4096:
                self._send_json(413, {"error": "Request body too large."})
                return
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            if not isinstance(body, dict):
                raise ValueError("Body must be a JSON object.")
        except Exception:
            self._send_json(400, {"error": "Invalid JSON request body."})
            return

        if body.get("include_metered"):
            self._send_json(403, {"error": "Metered Adaption dispatch is disabled on the public endpoint."})
            return

        forbidden = set(body.keys()) - {"scenario", "routes", "include_metered"}
        if forbidden:
            self._send_json(400, {"error": f"Unsupported fields: {sorted(forbidden)}"})
            return

        scenario_id = str(body.get("scenario") or "procurement-usd-eur")
        req_routes = body.get("routes")
        if req_routes is not None and not (isinstance(req_routes, list) and all(isinstance(x, str) for x in req_routes)):
            self._send_json(400, {"error": "routes must be a list of allowlisted free route IDs."})
            return

        code, result = asyncio.run(_run_demo(scenario_id, req_routes))
        self._send_json(code, result)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return
