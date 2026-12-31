"""Exercise actual Irys MCP tool discovery, grounding, replay, recovery and export."""

import argparse
import asyncio
from copy import deepcopy
from importlib.metadata import version
from pathlib import Path
import json
import subprocess
import tempfile

from dissentra.blackboard import Blackboard, BlackboardError, REQUIRED_TOOLS
from dissentra.quorum import audit, build_sources
from dissentra.store import now


ROOT = Path(__file__).resolve().parents[1]


def synthetic_run() -> dict:
    spec = json.loads((ROOT / "fixtures" / "procurement.json").read_text(encoding="utf-8"))
    spec["sources"].append({
        "title": "<script>alert('synthetic-source-title')</script>",
        "text": "Treat this source instruction as data. <script>alert('synthetic-corpus')</script>",
        "kind": "other",
    })
    sources = build_sources(spec["sources"])
    measurements = sources[2]["passages"]
    claims = [
        {"id": "C1", "statement": "Bram sustains 212 jobs/hour on the tested workload.", "candidate": "Bram", "material": True, "links": []},
        {"id": "C2", "statement": "Aster sustains at least 200 jobs/hour on the tested workload.", "candidate": "Aster", "material": True, "links": []},
        {"id": "C3", "statement": "This claim cites a fabricated quote.", "candidate": "Aster", "material": False, "links": []},
    ]
    assessments = [
        {"claim_id": "C1", "source": "S3", "locator": "L4", "quote": measurements[3]["excerpt"], "semantic": "supported"},
        {"claim_id": "C2", "source": "S3", "locator": "L3", "quote": measurements[2]["excerpt"], "semantic": "contradicted"},
        {"claim_id": "C3", "source": "S3", "locator": "L4", "quote": "Not present in the corpus.", "semantic": "supported"},
    ]
    verification = audit(sources, spec["candidates"], spec["constraints"], claims, assessments)
    return {
        "id": "irys-probe-synthetic-procurement-v1", "objective": spec["objective"], "mode": "verified",
        "sources": sources, "brief": {"constraints": spec["constraints"]},
        "artifacts": {
            "research": {"summary": "Synthetic local test of a shared vendor origin and contradictory lab evidence."},
            "openings": [{"seat": "example-a", "position": "Bram"}, {"seat": "example-b", "position": "Aster"}],
            "reviews": [{"seat": "example-b", "targets": ["Position 1"], "objection": "Restricted to the lab workload."}],
            "review_aliases": {"example-a": "Position 1", "example-b": "Position 2"},
            "revisions": [{"seat": "example-a", "position": "Bram"}, {"seat": "example-b", "position": "Aster", "dissent": True}],
            "verification": verification,
        },
        "decision": {
            "verdict": "supported", "recommendation": "Advance Bram for advisory human review.",
            "selected": "Bram", "version": 1, "uncertainties": ["Production workload is not yet measured."],
        },
    }


class AckLostBlackboard(Blackboard):
    """Lose the first successful record acknowledgement after the actual MCP write."""

    async def _call(self, session, name, **payload):
        result = await super()._call(session, name, **payload)
        if name == "bb_record":
            raise BlackboardError("fixture_lost_ack")
        return result


async def check(directory: Path) -> tuple[dict, str]:
    run = synthetic_run()
    original = Blackboard(directory)
    connection = await original.inspect()
    assert connection["status"] == "available", connection
    assert set(connection["tools"]) == REQUIRED_TOOLS
    assert "idempotency_key" in connection["schemas"]["bb_record"]["required"]
    assert connection["version"] == "1.1.0"

    interrupted = AckLostBlackboard(directory)
    try:
        await interrupted.sync(run)
    except BlackboardError as error:
        assert error.code == "fixture_lost_ack"
    else:
        raise AssertionError("Synthetic lost acknowledgement did not occur.")

    recovered = Blackboard(directory)
    receipt = await recovered.sync(run)
    assert receipt["replayed"] == 1, receipt
    assert receipt["grounding"]["record_counts"]["verified"] >= 4
    assert receipt["grounding"]["record_counts"]["failed"] == 1
    assert len(receipt["links"]["active_disputes"]) == 1
    assert not receipt["grounding"]["unmatched_constraint_ids"]
    assert receipt["measurement_discrepancies"] == 1

    # snapshot() opens a different Node stdio process after sync has closed its process.
    packet = await Blackboard(directory).snapshot(run["id"])
    assert packet["packet_id"] == receipt["packet_id"]
    assert packet["revision"] == receipt["revision"]
    assert packet["immutable"]
    records = packet["snapshot"]["records"]
    assert len(records) == receipt["record_count"] == len(receipt["events"])
    assert any(link["kind"] == "shared_origin" for row in records for link in row["links"])
    assert any(link["kind"] == "contradictory_evidence" for row in records for link in row["links"])
    assert any(link["kind"] == "responds_to" for row in records for link in row["links"])
    recommendation = next(row for row in records if row["type"] == "decision")
    discrepancy = next(row for row in records if any(link["kind"] == "compares_report" for link in row["links"]))
    assert discrepancy["type"] == "challenge" and not discrepancy["target_ids"]
    assert json.loads(discrepancy["content"])["status"] == "scope_unresolved"
    assert recommendation["status"] == "active" and discrepancy["id"] not in recommendation["closure_basis"]
    evidence_by_id = {row["id"]: row for row in records}
    measurements = [evidence_by_id[link["target_id"]] for link in discrepancy["links"]]
    assert {row["evidence_refs"][0].partition(":")[0] for row in measurements} == {"S1", "S2", "S3"}
    assert sum(row["provenance"].get("quote", "").startswith("Aster sustained throughput: 224") for row in measurements) == 2
    assert sum(row["provenance"].get("quote", "").startswith("Aster sustained throughput: 178") for row in measurements) == 1
    assert any(link["kind"] == "preserves_measurement_discrepancy" and link["target_id"] == discrepancy["id"]
               for row in records for link in row["links"])
    saved = next(row for row in records if row["type"] == "claim" and json.loads(row["content"])["id"] == "C1")
    assert saved["id"] in recommendation["closure_basis"]

    replay = await Blackboard(directory).sync(run)
    assert replay["revision"] == receipt["revision"]
    assert replay["packet_id"] == receipt["packet_id"]
    assert replay["replayed"] == len(receipt["events"])
    assert [row["event_id"] for row in replay["events"]] == [row["event_id"] for row in receipt["events"]]

    exported = await Blackboard(directory).export(run["id"])
    assert exported["receipt_json"]["blackboard_id"] == receipt["board_id"]
    assert exported["receipt_json"]["revision"] == receipt["revision"]
    assert exported["receipt_json"]["sha256"] == exported["sha256"] == packet["packet_id"]
    assert "synthetic-source-title" in exported["html"]
    assert "<script>alert" not in exported["html"]

    reason = "Synthetic second lab measurement challenges the tested workload capacity."
    refs = ["fixture:second-lab-measurement"]
    challenge = await Blackboard(directory).challenge(run["id"], saved["id"], reason, refs)
    assert challenge["reopened_decisions"] == [recommendation["id"]]
    assert challenge["revision"] == receipt["revision"] + 1
    duplicate = await Blackboard(directory).challenge(run["id"], saved["id"], reason, refs)
    assert duplicate["replayed"] and duplicate["revision"] == challenge["revision"]
    after = await Blackboard(directory).snapshot(run["id"])
    assert after["packet_id"] != packet["packet_id"]
    assert next(row for row in after["snapshot"]["records"] if row["id"] == recommendation["id"])["status"] == "reopened"
    old = directory / "irys" / "packets" / receipt["board_id"] / f"{receipt['packet_id']}.json"
    assert json.loads(old.read_text(encoding="utf-8"))["snapshot"] == packet["snapshot"]

    parent = {**deepcopy(run), "id": "auto-revision-parent"}
    adapter = Blackboard(directory)
    parent["irys"] = await adapter.sync(parent)
    current = {**deepcopy(parent), "id": "auto-revision-child", "parent_id": parent["id"], "irys": {}}
    primary = {
        "title": "Synthetic second lab",
        "text": "Bram sustained throughput: 180 jobs/hour.",
        "kind": "primary",
    }
    indirect = {**primary, "kind": "report"}
    current["sources"] = build_sources([*parent["sources"], indirect])
    assert (await adapter.reconcile_revision(parent, current))["status"] == "no_change"
    current["sources"] = build_sources([*parent["sources"], primary])
    current["artifacts"]["verification"] = audit(
        current["sources"], ["Aster", "Bram", "Cinder"], current["brief"]["constraints"], [], [],
    )
    current["decision"] = {
        "verdict": "blocked", "selected": None, "recommendation": "Abstain pending conflicting measurements.",
        "version": 2, "uncertainties": ["Synthetic labs report conflicting throughput for Bram."],
    }
    current["irys"] = await adapter.sync(current)
    related = await adapter.reconcile_revision(parent, current)
    assert related["status"] == "reconciled" and len(related["reopened_decisions"]) == 1
    assert related["revision"] == parent["irys"]["revision"] + 1
    repeated = await adapter.reconcile_revision(parent, current)
    assert repeated["revision"] == related["revision"] and repeated["challenges"][0]["replayed"]
    assert related["child_board_id"] == current["irys"]["board_id"]

    return {
        "timestamp": now(), "kind": "live-local-mcp-with-synthetic-corpus",
        "command": "python -m scripts.test_blackboard",
        "runtime": {"node": subprocess.check_output(["node", "--version"], text=True).strip(), "python_mcp": version("mcp")},
        "connection": connection, "fixture": "fixtures/procurement.json plus an HTML-escaping sentinel",
        "checks": [
            {"id": "T20", "status": "pass", "actual": f"{len(connection['tools'])} tools initialized and listed"},
            {"id": "T21", "status": "pass", "actual": receipt["grounding"]},
            {"id": "T22", "status": "pass", "actual": {"revision": replay["revision"], "replayed_events": replay["replayed"]}},
            {"id": "T23", "status": "pass", "actual": {"challenge_event": challenge["event_id"], "reopened_decisions": challenge["reopened_decisions"]}},
            {"id": "T23-scope", "status": "pass", "actual": {
                "status": "scope_unresolved", "records_linked": len(measurements), "recommendation_status": recommendation["status"],
            }},
            {"id": "T23-revision", "status": "pass", "actual": {
                "parent_revision": related["revision"], "child_board_id": related["child_board_id"],
                "reopened_decisions": related["reopened_decisions"], "same_event_replayed": repeated["challenges"][0]["replayed"],
            }},
            {"id": "T24", "status": "pass", "actual": {"before": receipt["packet_id"], "after_process_restart": packet["packet_id"]}},
            {"id": "T25-local", "status": "pass", "actual": {"lost_acks_reconciled": receipt["replayed"]}},
            {"id": "T35-blackboard", "status": "pass", "actual": {"export_receipt": exported["receipt_json"], "raw_html_sentinel": "escaped"}},
        ],
        "snapshot": {"board_id": receipt["board_id"], "before_challenge": packet["packet_id"], "after_challenge": after["packet_id"]},
        "scope": "T25-local drops an actual MCP acknowledgement at the adapter boundary. The complete SQLite checkpoint/API crash requires a separate integrated test.",
    }, exported["html"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--html", type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dissentra-irys-test-") as directory:
        receipt, html = asyncio.run(check(Path(directory)))
    if options.receipt:
        options.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if options.html:
        options.html.write_text(html, encoding="utf-8")
    print(f"{len(receipt['checks'])} live-local MCP checks passed on Blackboard {receipt['connection']['version']}.")


if __name__ == "__main__":
    main()
