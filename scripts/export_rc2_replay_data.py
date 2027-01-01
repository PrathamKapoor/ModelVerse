"""Export validated canonical ModelVerse replay captures for the RC2 React showcase.

Reads strictly from evidence/modelverse-live/, evidence/modelverse-quorum-benchmark.json,
and validates all SHA-256 source/passage digests, quote containment, approval digests,
and Irys Blackboard revision bindings before writing web-rc2/src/data/replayData.json.
Never includes secrets or API keys.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "evidence" / "modelverse-live"
OUTPUT = ROOT / "web-rc2" / "src" / "data" / "replayData.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(f"Replay validation failed: {msg}")


def _compact_run(run: dict, irys_export: dict, binding: dict | None = None) -> dict:
    sources = [
        {
            "id": s["id"],
            "title": s["title"],
            "kind": s["kind"],
            "origin": s.get("origin") or "Unknown",
            "originBasis": s.get("origin_basis") or "",
            "access": s.get("access") or "full",
            "hash": s["hash"],
            "passages": [
                {"locator": p["locator"], "excerpt": p["excerpt"], "hash": p["hash"]}
                for p in s["passages"]
            ],
        }
        for s in run["sources"]
    ]
    artifacts = run["artifacts"]
    aliases = artifacts.get("review_aliases") or {}
    council = []
    for opening in artifacts["openings"]:
        seat = opening["seat"]
        review = next((r for r in artifacts["reviews"] if r["seat"] == seat), {})
        revision = next((r for r in artifacts["revisions"] if r["seat"] == seat), {})
        council.append(
            {
                "seat": seat,
                "role": opening["role"],
                "provider": opening.get("provider") or "unknown",
                "model": opening.get("model") or "unknown",
                "position": opening.get("position") or None,
                "reason": opening["reason"],
                "alias": aliases.get(seat) or "Anonymous",
                "objection": review.get("objection") or "",
                "targets": review.get("targets") or [],
                "counterevidence": review.get("counterevidence") or [],
                "revisionAction": revision.get("action") or "unknown",
                "revisionReason": revision.get("reason") or "",
            }
        )
    verification = artifacts["verification"]
    return {
        "id": run["id"],
        "parentId": run.get("parent_id"),
        "supersededBy": run.get("superseded_by"),
        "version": run["version"],
        "title": run["title"],
        "objective": run["objective"],
        "status": run["status"],
        "verdict": run["decision"]["verdict"],
        "selected": run["decision"].get("selected"),
        "recommendation": run["decision"].get("recommendation") or "",
        "digest": run["decision"]["digest"],
        "dissent": run["decision"].get("dissent") or [],
        "uncertainties": run["decision"].get("uncertainties") or [],
        "review": run.get("review"),
        "research": {
            "approaches": (artifacts.get("research") or {}).get("approaches") or [],
            "coverage": (artifacts.get("research") or {}).get("coverage") or "",
        },
        "sources": sources,
        "origins": verification.get("origins") or [],
        "disputes": verification.get("measurement_disputes") or [],
        "claims": verification.get("claims") or [],
        "constraints": verification.get("constraints") or [],
        "council": council,
        "irys": {
            "status": run["irys"]["status"],
            "boardId": run["irys"]["board_id"],
            "revision": run["irys"]["revision"],
            "packetId": run["irys"]["packet_id"],
            "exportRevision": irys_export["revision"],
            "exportSha256": irys_export["sha256"],
            "binding": binding,
            "parentReconciliation": run["irys"].get("parent_reconciliation"),
        },
        "events": run["events"],
    }


def build() -> dict:
    initial = _load(CAPTURES / "original.json")
    approved = _load(CAPTURES / "approved.json")
    revised = _load(CAPTURES / "revised.json")
    proof = _load(CAPTURES / "living-decision.json")
    orig_board = _load(CAPTURES / "original-irys.json")
    parent_board = _load(CAPTURES / "approved-irys.json")
    child_board = _load(CAPTURES / "revised-irys.json")
    comparison = _load(CAPTURES / "comparison.json")
    quorum = _load(ROOT / "evidence" / "modelverse-quorum-benchmark.json")

    _require(all(r["request"].get("synthetic") for r in (initial, approved, revised)), "synthetic flag")
    _require(initial["id"] == approved["id"] == proof["parent"], "parent id")
    _require(revised["parent_id"] == approved["id"] and revised["id"] == proof["child"], "child id")
    _require(approved.get("superseded_by") == revised["id"], "superseded_by linkage")
    _require((approved["version"], revised["version"]) == (1, 2), "versions")
    _require(initial["decision"]["digest"] == approved["decision"]["digest"] == approved["review"]["dossier_digest"], "approval digest")
    _require(approved["review"]["decision"] == "approve", "approval state")
    _require(revised["review"] is None and revised["decision"]["verdict"] == "blocked", "blocked revision")
    _require(orig_board["board_id"] == initial["irys"]["board_id"], "orig board")
    _require(parent_board["board_id"] == approved["irys"]["board_id"] == proof["reconciliation"]["parent_board_id"], "parent board")
    _require(parent_board["revision"] == proof["reconciliation"]["revision"], "reopened revision")
    _require(parent_board["sha256"] == proof["reconciliation"]["packet_id"], "reopened packet")
    _require(child_board["board_id"] == revised["irys"]["board_id"] == proof["reconciliation"]["child_board_id"], "child board")
    _require(child_board["revision"] == revised["irys"]["revision"] == proof["child_revision"], "child revision")
    _require(child_board["sha256"] == revised["irys"]["packet_id"] == proof["child_packet"], "child packet")

    for rec in (approved, revised):
        passages = {}
        for s in rec["sources"]:
            _require(sha256(s["text"].encode("utf-8")).hexdigest() == s["hash"], f"source hash {s['id']}")
            for p in s["passages"]:
                _require(sha256(p["excerpt"].encode("utf-8")).hexdigest() == p["hash"], f"passage hash {s['id']}:{p['locator']}")
                passages[(s["id"], p["locator"])] = p["excerpt"]
        ver = rec["artifacts"]["verification"]
        for c in ver["claims"]:
            for link in c["links"]:
                if link["integrity"] == "pass":
                    _require(link["quote"] in passages.get((link["source"], link["locator"]), ""), "quote containment")
        for rule in ver["constraints"]:
            for ev in rule["evidence"]:
                _require(ev["quote"] in passages.get((ev["source"], ev["locator"]), ""), "constraint quote")

    v1_binding = {
        "capture": "after_reopening",
        "dossierRevision": approved["irys"]["revision"],
        "exportRevision": parent_board["revision"],
        "reopenedDecisions": proof["reconciliation"]["reopened_decisions"],
    }

    data = {
        "schemaVersion": "1.0.0-rc.2",
        "label": "Recorded synthetic investigation",
        "readOnly": True,
        "proof": {
            "parentId": proof["parent"],
            "childId": proof["child"],
            "selectedBefore": proof["selected"],
            "verdictAfter": proof["child_verdict"],
            "approvalRevision": proof["approval_revision"],
            "reopenedRevision": proof["reconciliation"]["revision"],
            "reopenedDecisions": proof["reconciliation"]["reopened_decisions"],
            "childRevision": proof["child_revision"],
            "rejectedApprovals": proof["rejected_approvals"],
        },
        "versions": [
            _compact_run(approved, parent_board, v1_binding),
            _compact_run(revised, child_board, None),
        ],
        "comparison": {
            "limitations": comparison.get("limitations") or [],
            "results": [
                {
                    "mode": r["mode"],
                    "selected": r["selected"],
                    "verdict": r["verdict"],
                    "attempts": r["attempts"],
                    "distinctModels": len(r.get("distinct_effective_models") or []),
                }
                for r in comparison["results"]
            ],
        },
        "quorumSuite": {
            "passed": quorum["passed"],
            "total": quorum["total"],
            "holdoutPassed": quorum["partitions"]["holdout"]["passed"],
            "holdoutTotal": quorum["partitions"]["holdout"]["total"],
            "hardConstraintViolations": quorum["hard_constraint_violations"],
        },
    }
    return data


def main() -> None:
    data = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote validated replay data to {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
