"""Run a small, externally labelled comparison on ModelVerse's local API."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "procurement.json"
FREE_SLOTS = ("nim_2", "nim_3", "nim_4")
ACTIVE = {"queued", "running", "waiting"}
MODES = ("single", "vote", "council", "verified")
CASE = {
    "id": "PROCUREMENT-01",
    "acceptance_refs": ["B01", "T12", "T14"],
    "dataset_version": "procurement-v1",
    "title": "Synthetic procurement: shared reports and hard constraints",
    "synthetic": True,
    "expected_candidate": "Bram",
    "failures": {"Aster": "sustained throughput", "Cinder": "total cost"},
    "same_origin": ["S1", "S2"],
    "independent_origin": "S3",
    "basis": "Primary report lines L3-L8 and explicit lineage in each report's first line.",
}
FIXTURE_FIELDS = ("objective", "rubric", "constraints", "candidates", "sources")


def counts(numerator, denominator):
    return {"count": numerator, "total": denominator}


def all_reported(invocations, read):
    values = [read(row) for row in invocations]
    if not values or any(value is None for value in values):
        return None
    return sum(values)


def score(run, elapsed, observed):
    decision = run.get("decision") or {}
    artifacts = run.get("artifacts", {})
    verification = artifacts.get("verification", {})
    candidate = decision.get("selected")
    labels = set((run.get("request") or {}).get("candidates") or [CASE["expected_candidate"], *CASE["failures"]])
    positions = [row.get("position") for row in artifacts.get("openings", [])]
    tally = Counter(position for position in positions if position in labels)
    unresolved = [position for position in positions if position is not None and position not in labels]
    opening_count = len(positions)
    unanimous = opening_count >= 2 and len(tally) == 1 and sum(tally.values()) == opening_count
    material_claims = [row for row in verification.get("claims", []) if row.get("material")]
    all_links = [link for row in material_claims for link in row.get("links", [])]
    groups = {row["source"]: row for row in verification.get("origins", [])}
    origin_result = None
    expected_exclusions = None
    if all(source in groups for source in ("S1", "S2", "S3")):
        comparisons = [("S1", "S2", True), ("S1", "S3", False), ("S2", "S3", False)]
        hits = sum(
            (groups[left]["group"] == groups[right]["group"]) == same
            and groups[left]["status"] == groups[right]["status"] == "known"
            for left, right, same in comparisons
        )
        origin_result = counts(hits, len(comparisons))
    if verification:
        failed = {(row["candidate"], row["metric"]) for row in verification.get("constraints", [])
                  if row["status"] == "fail"}
        expected_exclusions = counts(sum(item in failed for item in CASE["failures"].items()), len(CASE["failures"]))
    invocations = run.get("invocations", [])
    cost = all_reported(invocations, lambda row: Decimal(row["cost_credits"]) if row.get("cost_credits") is not None else None)
    turn_times = [row["latency_ms"] for row in invocations if row.get("latency_ms") is not None]
    return {
        "case_id": CASE["id"], "mode": run["mode"], "run_id": run["id"], "kind": "live_provider_on_synthetic_corpus",
        "status": run["status"], "verdict": decision.get("verdict"), "selected": candidate,
        "error": run.get("error"),
        "correctness": counts(int(candidate == CASE["expected_candidate"]), 1) if decision else counts(0, 0),
        # F12: independent feasibility check requires a real candidate with no known constraint failure.
        "constraint_compliance": counts(int(candidate in labels and candidate not in CASE["failures"]), 1) if candidate else counts(0, 0),
        "incorrect_unanimous_openings": counts(int(unanimous and CASE["expected_candidate"] not in tally), int(unanimous)),
        "opening_votes": dict(tally), "opening_count": opening_count,
        "unresolved_positions": unresolved,
        "opening_abstentions": opening_count - sum(tally.values()) - len(unresolved),
        "source_origin_pairs": origin_result, "hard_constraint_failures_detected": expected_exclusions,
        "unknown_origin_count": sum(row["status"] == "unknown" for row in groups.values()) if verification else None,
        "material_claims_without_support": counts(sum(row["status"] != "supported" for row in material_claims), len(material_claims)) if verification else None,
        "citation_integrity": counts(sum(row.get("integrity") == "pass" for row in all_links), len(all_links)) if verification else None,
        "distinct_effective_models": sorted({row["effective_model"] for row in invocations if row.get("effective_model")}),
        "attempts": len(invocations),
        "budget_amendments": run.get("budget_amendments", []),
        "attempt_statuses": dict(Counter(row["status"] for row in invocations)),
        "input_tokens": all_reported(invocations, lambda row: (row.get("usage") or {}).get("input_tokens")),
        "output_tokens": all_reported(invocations, lambda row: (row.get("usage") or {}).get("output_tokens")),
        "cost_credits": str(cost) if cost is not None else None,
        "elapsed_seconds": elapsed,
        "provider_latency_ms_sum": sum(turn_times) if turn_times else None,
        "timed_provider_attempts": len(turn_times),
        "dissent_retained": len(decision.get("dissent", [])) if decision else None,
        "irys": {key: run.get("irys", {}).get(key) for key in ("status", "board_id", "revision", "packet_id")},
        "observation": observed,
    }


def fetch(client, route):
    response = client.get(route)
    response.raise_for_status()
    return response.json()


def wait_for_run(client, run_id, seconds):
    deadline = time.monotonic() + seconds
    while True:
        run = fetch(client, "/v1/runs/" + run_id)
        if run["status"] not in ACTIVE or time.monotonic() >= deadline:
            return run
        time.sleep(.8)


def validated_url(argument):
    parsed = urlsplit(argument)
    if (parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise argparse.ArgumentTypeError("Use the loopback URL of the ModelVerse app.")
    return argument.rstrip("/")


def normalize(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: normalize(nested) for key, nested in value.items()
                if nested not in ("", None) and not (key == "access" and nested == "full")
                and not (key == "pdf_page_starts" and nested == [])}
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def corpus_hash(fixture):
    frozen = normalize({field: fixture.get(field) for field in FIXTURE_FIELDS})
    return sha256(json.dumps(frozen, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_reference(current, fixture, mode, roster=None):
    supplied = current["request"]
    if current["mode"] != mode or not supplied.get("synthetic"):
        raise ValueError("The reused run must match the selected mode and use the synthetic procurement dossier.")
    if any(normalize(supplied.get(key)) != normalize(fixture.get(key)) for key in FIXTURE_FIELDS):
        raise ValueError("The reused verified run does not match the benchmark corpus and brief.")
    seats = tuple(supplied["seats"])
    expected = roster[:1] if roster and mode == "single" else roster
    if (expected and seats != expected) or set(seats) - set(FREE_SLOTS) or supplied.get("allow_unknown_cost") or Decimal(supplied["spend_cap_credits"]):
        raise ValueError("The reused run must match the benchmark's authorized free roster.")
    if mode == "single" and len(seats) != 1:
        raise ValueError("The reused run must use the same free slots as the comparison.")
    return supplied


def write_report(report, out):
    report["updated_at"] = datetime.now(timezone.utc).isoformat()
    out.parent.mkdir(parents=True, exist_ok=True)
    pending = out.with_suffix(".pending")
    pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    pending.replace(out)


def refresh_verified(client, fixture, out, run_id):
    report = json.loads(out.read_text(encoding="utf-8"))
    previous = next(row for row in report["results"] if row["mode"] == "verified")
    if previous["run_id"] != run_id:
        raise ValueError("Use the same verified run ID recorded by the comparison.")
    summary = fetch(client, "/v1/runs/" + run_id)
    validate_reference(summary, fixture, "verified", tuple(report["policy"]["seats"]))
    latest = wait_for_run(client, run_id, summary["request"]["max_seconds"] + 30)
    current = score(latest, None, "Refreshed the same live run after checkpoint recovery.")
    if current != previous:
        observations = report.setdefault("earlier_verified_observations", [])
        observations.append(previous)
        report["results"] = [current if row["mode"] == "verified" else row for row in report["results"]]
        limitation = "Verified used a disclosed execution-cap amendment after an interrupted run. This comparison did not hold realized call expenditure constant."
        if current["budget_amendments"] and limitation not in report["limitations"]:
            report["limitations"].append(limitation)
        write_report(report, out)
    print("verified", current["status"], current["selected"], current["attempts"], current["correctness"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", type=validated_url, default="http://127.0.0.1:8765")
    parser.add_argument("--live-consent", action="store_true", help="Allow the synthetic fixture to reach the free NVIDIA developer routes.")
    parser.add_argument("--refresh-verified", help="Refresh the same recorded verified run after recovery. Performs GET requests only.")
    parser.add_argument("--existing-verified", help="Reuse a matching already-authorized run.")
    parser.add_argument("--existing-single", help="Reuse a budget-matched single-model run.")
    parser.add_argument("--allow-unmatched-single-budget", action="store_true", help="Explicitly disclose a reused single run whose upper cap differed.")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "benchmark.json")
    args = parser.parse_args()
    if not args.live_consent and not args.refresh_verified:
        parser.error("--live-consent is required")
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
    budget_fields = ("max_calls", "max_seconds", "max_tokens", "max_total_tokens")
    report = {
        "cases": [{**CASE, "corpus_sha256": corpus_hash(fixture),
                   "fixture_file_sha256_at_launch": sha256(FIXTURE.read_bytes()).hexdigest()}], "results": [],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "One synthetic case per mode. Outcomes are descriptive.",
            "Case and available model identities are matched. Single mode uses the first seat only.",
            "A shared upper budget is used. Each strategy can consume different calls and tokens.",
            "Post-hoc semantic labels for individual claims are not independently scored by this runner.",
            "A missing value represents unavailable measurement or a stage not implemented by that comparator.",
            "Polling elapsed time is recorded only for launches by this runner and includes local orchestration.",
            "Freeform positions are unresolved and excluded from opening agreement denominators.",
        ],
    }
    with httpx.Client(base_url=args.url, timeout=15, trust_env=False) as client:
        if args.refresh_verified:
            refresh_verified(client, fixture, args.out, args.refresh_verified)
            return
        routes = {route["id"]: route for route in fetch(client, "/v1/connections")["routes"]}
        saved = None
        budget_source = fixture
        roster = tuple(fixture["seats"])
        if args.existing_verified:
            saved = fetch(client, "/v1/runs/" + args.existing_verified)
            budget_source = validate_reference(saved, fixture, "verified")
            roster = tuple(budget_source["seats"])
        if len(roster) < 3 or any(slot not in FREE_SLOTS or routes.get(slot, {}).get("cost_status") != "free" for slot in roster):
            parser.error("The app does not report the benchmark seats as approved free developer routes")
        budget = {key: budget_source[key] for key in budget_fields if key in budget_source}
        report["policy"] = {**budget, "seats": list(roster), "allow_unknown_cost": False, "spend_cap_credits": 0}
        saved_single = None
        if len(set(roster)) != len(roster):
            report["limitations"].append("Council slots repeat a model. Openings are separate requests, with reduced model diversity.")
        if args.existing_single:
            saved_single = fetch(client, "/v1/runs/" + args.existing_single)
            single_policy = validate_reference(saved_single, fixture, "single", roster)
            different = {key: single_policy.get(key) for key, value in budget.items() if single_policy.get(key) != value}
            if different:
                if not args.allow_unmatched_single_budget:
                    raise ValueError("The reused single-model run did not use the matched budget.")
                report["policy"]["single_budget_overrides"] = different
                report["limitations"].append("The reused single run had different upper limits; see its overrides.")
            saved_single = wait_for_run(client, saved_single["id"], budget_source["max_seconds"] + 30)
        for mode in MODES:
            existing = saved if mode == "verified" else saved_single if mode == "single" else None
            if existing:
                run = wait_for_run(client, existing["id"], existing["request"]["max_seconds"] + 30)
                elapsed = None
                observed = "Reused matching live run."
            else:
                request = {**deepcopy(fixture), **budget, "mode": mode, "consent": True,
                           "seats": list(roster[:1] if mode == "single" else roster),
                           "allow_unknown_cost": False, "spend_cap_credits": 0}
                started = time.monotonic()
                response = client.post("/v1/runs", json=request, headers={"Idempotency-Key": str(uuid4())})
                response.raise_for_status()
                run = wait_for_run(client, response.json()["id"], request["max_seconds"] + 30)
                elapsed = round(time.monotonic() - started, 2)
                observed = "Submitted and polled using the local benchmark API client."
            result = score(run, elapsed, observed)
            report["results"].append(result)
            write_report(report, args.out)
            print(mode, result["status"], result["selected"], result["attempts"], result["correctness"], flush=True)


if __name__ == "__main__":
    main()
