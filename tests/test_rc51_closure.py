"""Dedicated RC5.1 regression tests closing E-R5-01..E-R5-12."""
from __future__ import annotations

import asyncio
import base64
import io
import json
from pathlib import Path

import httpx
import pytest

from dissentra.api import (
    INTEGRITY_MANIFEST_VERSION,
    build_integrity_manifest,
    create_app,
    decision_class,
    verify_integrity_manifest,
    verify_record_consistency,
)
from dissentra.blackboard import Blackboard
from dissentra.quorum import audit, build_sources, decide
from dissentra.store import Conflict, Store
from test_runner import FakeBlackboard, FakeProviders


async def _poll(c: httpx.AsyncClient, rid: str) -> dict:
    cur = {}
    for _ in range(120):
        cur = (await c.get(f"/v1/runs/{rid}")).json()
        if cur["status"] not in {"queued", "running", "waiting"}:
            return cur
        await asyncio.sleep(0.03)
    return cur


# --- E-R5-01 / E-R5-02: Real local Irys custody for adaptive deterministic & disputed rejection ---
def test_e_r5_01_02_adaptive_requires_live_custody_and_rejects_disputed_board(tmp_path):
    if not (Path(__file__).resolve().parents[1] / ".dissentra" / "upstream" / "blackboard-1.1.0.mjs").is_file():
        pytest.skip("Local Blackboard bundle not installed")

    async def scenario():
        board = Blackboard(tmp_path / "board")
        app = create_app(tmp_path / "store", providers=FakeProviders(), blackboard=board)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1", timeout=30) as ac:
            body = {
                "title": "Adaptive real custody",
                "objective": "Verify zero-call adaptive creates real Irys packet and blocks challenged approval.",
                "candidates": ["A", "B"],
                "constraints": [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
                "sources": [
                    {"title": "A quote", "kind": "primary", "text": "A cost: 80 USD."},
                    {"title": "B quote", "kind": "primary", "text": "B cost: 200 USD."},
                ],
                "mode": "adaptive",
                "seats": ["nim_2"],
                "consent": False,
            }
            created = await ac.post("/v1/runs", json=body)
            assert created.status_code == 202
            run = await _poll(ac, created.json()["id"])
            assert run["invocations"] == []
            assert run["decision"]["selected"] == "A"
            assert run["irys"]["status"] == "synced"

            # Challenge the decision on the real local Blackboard 1.1.0 MCP
            snap = await board.snapshot(run["id"])
            dec_rec = next(r for r in snap["snapshot"]["records"] if r["type"] == "decision")
            await board.challenge(run["id"], dec_rec["id"], "Independent challenge for E-R5-01", [])

            # Approval MUST now fail closed with HTTP 409!
            apr = await ac.post(f"/v1/runs/{run['id']}/review", json={"version": 1, "decision": "approve"})
            assert apr.status_code == 409
            assert "reopened" in apr.json()["detail"].lower() or "changed" in apr.json()["detail"].lower()
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- E-R5-03: Real pdfplumber table PDF establishes hard constraints ---
def test_e_r5_03_real_pdf_table_establishes_measurement(tmp_path):
    pytest.importorskip("pdfplumber")
    colors = pytest.importorskip("reportlab.lib.colors")
    plat = pytest.importorskip("reportlab.platypus")

    pdf = io.BytesIO()
    t = plat.Table([["Vendor", "Metric", "Value", "Currency"], ["A", "cost", "80", "USD"], ["B", "cost", "200", "USD"]])
    t.setStyle(plat.TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
    plat.SimpleDocTemplate(pdf).build([t])

    async def scenario():
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            imp = await ac.post("/v1/sources/pdf", json={"filename": "quotes.pdf", "data_base64": base64.b64encode(pdf.getvalue()).decode()})
            assert imp.status_code == 200
            src = imp.json()
            src["kind"] = "primary"
            body = {
                "title": "PDF table check",
                "objective": "Verify extracted pdfplumber table cells drive hard constraints.",
                "candidates": ["A", "B"],
                "constraints": [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
                "sources": [src],
                "mode": "adaptive",
                "seats": ["nim_2"],
                "consent": False,
            }
            rid = (await ac.post("/v1/runs", json=body)).json()["id"]
            run = await _poll(ac, rid)
            assert run["status"] == "awaiting_review"
            assert run["decision"]["selected"] == "A"
            ver = run["artifacts"]["verification"]
            assert ver["eligible"] == ["A"] and ver["excluded"] == ["B"]
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- E-R5-04: Conflict report, lowercase currency, scientific notation all block ---
def test_e_r5_04_conflicts_and_formats_handled_strictly():
    constraints = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    for srcs in (
        [{"kind": "primary", "title": "P", "text": "A cost: 80 USD."}, {"kind": "report", "title": "R", "text": "A cost: 200 USD."}],
        [{"kind": "primary", "title": "P", "text": "A cost: 80 USD.\nA cost: 200 usd."}],
        [{"kind": "primary", "title": "P", "text": "A cost: 80 USD.\nA cost: 2.00e2 USD."}],
    ):
        ver = audit(build_sources(srcs), ["A"], constraints, [], [])
        assert ver["eligible"] == []
        assert ver["constraints"][0]["status"] == "unknown"
    # Natural language & plaintext table succeed cleanly
    for txt in ("Vendor A's cost is 80 USD.", "Vendor | Cost | Currency\nA | 80 | USD"):
        ver = audit(build_sources([{"kind": "primary", "title": "P", "text": txt}]), ["A"], constraints, [], [])
        assert ver["eligible"] == ["A"]
        assert ver["constraints"][0]["status"] == "pass"


# --- E-R5-06: Strict provenance rejects forged source, bad locator, duplicate row_id, malformed ---
def test_e_r5_06_structured_provenance_quarantine():
    srcs = build_sources([{"kind": "primary", "title": "P", "text": "A cost: 80 USD.\nUnrelated footer"}])
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    rows = [
        {"row_id": "R1", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "P99:L99", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": False},
        {"row_id": "R2", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L1", "quote": "Unrelated footer", "extraction_method": "text", "confirmed": True},
        {"row_id": "R3", "candidate": "A", "metric": "cost", "raw_value": "garbage", "raw_unit": "USD", "source_id": "S1", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "DUP", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "DUP", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "BADSRC", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "missing", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": True},
    ]
    res = audit(srcs, ["A"], cons, [], [], structured_evidence=rows)
    assert all(not r["independently_verified"] for r in res["structured_evidence"])
    assert res["eligible"] == ["A"]  # Forged/invalid rows are quarantined, do not DoS valid primary!


# --- E-R5-07: Nested decision content digest mismatch rejected ---
def test_e_r5_07_nested_blackboard_digest_mismatch_rejected(tmp_path):
    class BadDigestBoard(FakeBlackboard):
        async def sync(self, run):
            r = await super().sync(run)
            self.board_id = r["board_id"]
            return r

        async def snapshot(self, run_id):
            return {
                "blackboard_id": self.board_id,
                "snapshot": {"records": [{"type": "decision", "status": "active", "content": json.dumps({"digest": "wrong"})}]},
            }

    async def scenario():
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=BadDigestBoard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            rid = (await ac.post("/v1/runs", json={
                "title": "Digest test", "objective": "Verify nested decision digest mismatch is rejected.",
                "candidates": ["A"], "constraints": [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
                "sources": [{"title": "S", "kind": "primary", "text": "A cost: 80 USD."}],
                "mode": "adaptive", "seats": ["nim_2"], "consent": False,
            })).json()["id"]
            await _poll(ac, rid)
            apr = await ac.post(f"/v1/runs/{rid}/review", json={"version": 1, "decision": "approve"})
            assert apr.status_code == 409
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- E-R5-09: Duplicate effective model family cannot outvote distinct family ---
def test_e_r5_09_duplicate_family_tie_abstains():
    ver = audit(build_sources([
        {"kind": "primary", "title": "A", "text": "A cost: 80 USD."},
        {"kind": "primary", "title": "B", "text": "B cost: 90 USD."},
    ]), ["A", "B"], [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}], [], [])
    indep = {"seats": [
        {"seat": "s1", "model": "nvidia/nemotron-3.5-super-vl-120b-a12b", "family": "nemotron-3.5-super"},
        {"seat": "s2", "model": "nvidia/nemotron-3.5-super-vl-120b-a12b", "family": "nemotron-3.5-super"},
        {"seat": "s3", "model": "nvidia/nemotron-3-ultra-550b-a55b", "family": "nemotron-3-ultra"},
    ]}
    revs = [
        {"seat": "s1", "position": "A"},
        {"seat": "s2", "position": "A"},
        {"seat": "s3", "position": "B"},
    ]
    d = decide(ver, revs, {}, 1, independence=indep)
    assert d["selected"] is None
    assert d["verdict"] == "blocked"
    assert d["vote_tally_independent"] == {"A": 1, "B": 1}


# --- E-R5-10: Atomic outbox ack rolls back both run & outbox on fault + collision rejection ---
def test_e_r5_10_atomic_ack_and_collision_rejection(tmp_path):
    store = Store(tmp_path)
    run, _ = store.create({
        "title": "Outbox test", "objective": "Verify outbox collision and atomic ack rollback.",
        "candidates": ["A"], "constraints": [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
        "sources": [{"title": "S", "kind": "primary", "text": "A cost: 50 USD."}],
        "mode": "adaptive", "seats": ["nim_2"], "consent": False, "rubric": [],
        "max_calls": 4, "max_tokens": 512, "max_total_tokens": 10000, "max_seconds": 60, "spend_cap_credits": 0,
    }, build_sources([{"title": "S", "kind": "primary", "text": "A cost: 50 USD."}]))
    r1, g1 = store.get_with_generation(run["id"])
    g2 = store.save_with_outbox_if_generation(r1, g1, {"op_id": "op-1", "op_type": "review_sync", "payload_digest": "aaa"})
    with pytest.raises(Conflict):
        store.enqueue_outbox("op-1", run["id"], "review_sync", "DIFFERENT")
    # Stale generation on ack MUST leave outbox pending!
    with pytest.raises(Conflict):
        store.ack_outbox_and_save_if_generation(r1, g1, "op-1", "synced", None)
    assert store.list_outbox(run_id=run["id"])[0]["state"] == "pending"
    # Fresh generation commits BOTH atomically!
    store.ack_outbox_and_save_if_generation(r1, g2, "op-1", "synced", None)
    assert store.list_outbox(run_id=run["id"])[0]["state"] == "synced"


# --- E-R5-12: Lifecycle truth table never labels queued/failed/cancelled as verified ---
def test_e_r5_12_truth_table():
    for mode in ("adaptive", "verified", "deep"):
        for status in ("queued", "running", "waiting", "cancelled", "failed"):
            assert decision_class({"mode": mode, "status": status, "invocations": []}) == "not_verified"
    assert INTEGRITY_MANIFEST_VERSION == "2.0"
