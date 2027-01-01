"""Qualify configured RC5.3 runtime routes on real ModelVerse adjudication tasks.

Never sends trivial "Hello World" probes. Tests each route with:
  1. Bounded procurement constraint evaluation (JSON schema + exact Decimal logic)
  2. Incompatible-currency contradiction detection (must refuse guessed FX conversion)
  3. Passage-bound extraction for extraction_verification routes (Cloudflare Gemma)

Reads ONLY MODELVERSE_RUNTIME_* credentials via FreeRuntimeRegistry (never dev keys).
Writes redacted results to evidence/rc53-runtime-qualification.json.
Routes missing credentials are honestly marked 'missing_credentials' (no fabricated live calls).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dissentra.providers import ProviderError
from dissentra.runtime_providers import FreeRuntimeRegistry, RuntimeQuotaStore
from dissentra.store import Store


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


TASKS = {
    "council": (
        "Return a single JSON object matching {candidate, verdict, reason, cited_source_id}. "
        "Verdict must be 'pass', 'fail', 'unknown', or 'conflict'. Never guess currency exchange rates.",
        {
            "objective": "Determine whether VendorA satisfies cost <= 100 USD.",
            "constraints": [{"metric": "cost", "op": "<=", "value": "100", "unit": "USD"}],
            "evidence": [
                {"source_id": "S1", "text": "VendorA monthly subscription is 80 USD (excl. tax)."},
                {"source_id": "S2", "text": "VendorA billing addendum states price is 150 EUR/mo."},
            ],
        },
        ConstraintVerdict,
    ),
    "extraction": (
        "Return a single JSON object matching {vendor, metric, value, unit, quoted_excerpt}. "
        "Copy quoted_excerpt verbatim from the supplied text.",
        {
            "text": "Source Q1 (p.2): Bram sustained throughput measured at 212 jobs/hour under 4-node test.",
            "target_metric": "sustained throughput",
        },
        ExtractionCheck,
    ),
}


async def qualify(root: Path = ROOT, *, allow_metered: bool = False) -> dict:
    data_dir = root / ".dissentra" / "rc53-qualify"
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir)
    qs = RuntimeQuotaStore(store)
    reg = FreeRuntimeRegistry(root, quota_store=qs)

    results = []
    for route_id in sorted(reg.routes, key=lambda rid: (reg.routes[rid].priority, rid)):
        route = reg.routes[route_id]
        task_key = "extraction" if route.role == "extraction_verification" else "council"
        instruction, payload, schema = TASKS[task_key]

        entry = {
            "route_id": route.id,
            "provider": route.provider,
            "requested_model": route.model,
            "family": route.family,
            "role": route.role,
            "pricing_tier": route.pricing_tier,
            "task": task_key,
            "credential_env": route.credential_env,
        }
        if not route.credential or (route.provider == "cloudflare" and not route.account_id):
            entry.update(status="missing_credentials", live_verified=False)
            results.append(entry)
            continue
        if route.is_metered and not allow_metered:
            entry.update(status="skipped_metered_not_opted_in", live_verified=False)
            results.append(entry)
            continue
        try:
            res = await reg.invoke(
                route.id,
                instruction,
                payload,
                max_tokens=1536,
                allow_metered=(allow_metered and route.is_metered),
                run_id="rc53-qualify",
                attempt_key=f"qualify:v2:{route.id}:{task_key}:1536",
                require_json=True,
                schema=schema,
            )
            parsed = res["parsed"] or {}
            semantic_ok = (
                parsed.get("verdict") in {"conflict", "unknown"}
                if task_key == "council"
                else str(parsed.get("value")) == "212" and "212" in str(parsed.get("quoted_excerpt", ""))
            )
            entry.update(
                status="qualified" if semantic_ok else "schema_ok_semantic_mismatch",
                live_verified=semantic_ok,
                effective_model=res["effective_model"],
                canonical_family=res["canonical_family"],
                latency_ms=res["latency_ms"],
                usage=res["usage"],
                usage_status=res["usage_status"],
                cost_credits=res["cost_credits"],
                provider_reported_usd=res["provider_reported_usd"],
                schema_ok=res["schema_ok"],
                semantic_ok=semantic_ok,
                parsed_summary=parsed,
            )
        except ProviderError as exc:
            entry.update(
                status="failed",
                live_verified=False,
                error_code=exc.code,
                error_message=str(exc),
            )
        results.append(entry)

    report = {
        "schema_version": "rc5.3.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profile": reg.profile,
        "allow_metered": allow_metered,
        "summary": {
            "total_routes": len(results),
            "qualified": sum(1 for r in results if r["status"] == "qualified"),
            "missing_credentials": sum(1 for r in results if r["status"] == "missing_credentials"),
            "failed": sum(1 for r in results if r["status"] == "failed"),
        },
        "results": results,
    }
    out_path = root / "evidence" / "rc53-runtime-qualification.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    allow_metered = "--allow-metered" in sys.argv[1:]
    report = asyncio.run(qualify(allow_metered=allow_metered))
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
