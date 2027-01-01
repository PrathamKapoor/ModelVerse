"""RC5.3 Correctness closure tests for independent audit findings N01-N08."""
from __future__ import annotations

import asyncio
import json

import httpx

from dissentra.api import create_app
from dissentra.quorum import audit, build_sources
from test_runner import FakeBlackboard, FakeProviders


# --- N01: Deep second pass MUST preserve structured_evidence conflicts ---
def test_n01_deep_second_pass_preserves_structured_conflict(tmp_path):
    async def scenario():
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            body = {
                "title": "N01 deep conflict",
                "objective": "Verify deep mode second pass retains structured price correction conflict.",
                "candidates": ["Bram"],
                "constraints": [{"metric": "total cost", "op": "<=", "value": 1200, "unit": "USD"}],
                "sources": [{"title": "Quote", "kind": "primary", "text": "Bram total cost: 1120 USD."}],
                "structured_evidence": [{
                    "row_id": "R1", "candidate": "Bram", "metric": "total cost",
                    "raw_value": "1400", "original_value": "1120", "raw_unit": "USD",
                    "source_id": "S1", "locator": "L1", "quote": "Bram total cost: 1120 USD.",
                    "extraction_method": "table", "confirmed": True, "correction_reason": "Revised invoice",
                }],
                "mode": "deep", "seats": ["nim_2", "nim_3", "nim_4"], "consent": True,
            }
            rid = (await ac.post("/v1/runs", json=body)).json()["id"]
            for _ in range(100):
                cur = (await ac.get(f"/v1/runs/{rid}")).json()
                if cur["status"] not in {"queued", "running", "waiting"}:
                    break
                await asyncio.sleep(0.03)
            ver = cur["artifacts"]["verification"]
            assert len(ver["structured_conflicts"]) == 1
            assert ver["constraints"][0]["status"] == "unknown"
            assert cur["status"] == "blocked"
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- N02: Duplicate metric header columns stay unresolved regardless of order ---
def test_n02_duplicate_metric_columns_block_both_orders():
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    for table in (
        "Vendor | Cost | Cost | Currency\nJuniper | 150 | 80 | USD",
        "Vendor | Cost | Cost | Currency\nJuniper | 80 | 150 | USD",
    ):
        ver = audit(build_sources([{"kind": "primary", "title": "T", "text": table}]), ["Juniper"], cons, [], [])
        assert ver["constraints"][0]["status"] == "unknown"
        assert ver["eligible"] == []


# --- N03: Inline vs column currency mismatch and cross-source currency conflict ---
def test_n03_currency_conflicts_block():
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    t_inline = audit(
        build_sources([{"kind": "primary", "title": "T", "text": "Vendor | Cost | Currency\nA | 80 USD | EUR"}]),
        ["A"], cons, [], [],
    )
    assert t_inline["constraints"][0]["status"] == "unknown"
    t_cross = audit(
        build_sources([
            {"kind": "primary", "title": "P1", "text": "A cost: 80 USD."},
            {"kind": "primary", "title": "P2", "text": "A cost: 150 EUR."},
        ]),
        ["A"], cons, [], [],
    )
    assert t_cross["constraints"][0]["status"] == "unknown"


# --- N04: Revision blocked while parent has pending Irys review sync ---
def test_n04_revision_blocked_during_pending_sync(tmp_path):
    async def scenario():
        board = FakeBlackboard(fail=True)
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=board)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            rid = (await ac.post("/v1/runs", json={
                "title": "N04 pending sync", "objective": "Block revise while parent Irys sync is pending.",
                "candidates": ["A"], "constraints": [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
                "sources": [{"title": "S", "kind": "primary", "text": "A cost: 80 USD."}],
                "mode": "adaptive", "seats": ["nim_2"], "consent": False,
            })).json()["id"]
            for _ in range(80):
                cur = (await ac.get(f"/v1/runs/{rid}")).json()
                if cur["status"] not in {"queued", "running", "waiting"}:
                    break
                await asyncio.sleep(0.03)
            assert cur["status"] == "partial" and cur["irys"]["status"] == "pending"
            rev = await ac.post(f"/v1/runs/{rid}/revise", json={"version": 1, "additional_sources": []})
            assert rev.status_code == 409
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- N05: Confirmed row quoting wrong supplier, metric, currency, or missing value NOT independent ---
def test_n05_row_verification_requires_full_semantic_binding():
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    srcs = build_sources([{
        "kind": "primary", "title": "P",
        "text": "Vendor A note.\nVendor B cost: 80 USD.\nVendor A latency: 80 USD.\nVendor A cost: 80 EUR.",
    }])
    rows = [
        {"row_id": "R1", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L1", "quote": "Vendor A note.", "extraction_method": "text", "confirmed": True},
        {"row_id": "R2", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L2", "quote": "Vendor B cost: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "R3", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L3", "quote": "Vendor A latency: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "R4", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "source_id": "S1", "locator": "L4", "quote": "Vendor A cost: 80 EUR.", "extraction_method": "text", "confirmed": True},
    ]
    ver = audit(srcs, ["A"], cons, [], [], structured_evidence=rows)
    assert all(r["independently_verified"] is False for r in ver["structured_evidence"])


# --- N06: /mo vs /yr detected; unrelated annual training prose ignored ---
def test_n06_period_abbreviations_and_scoped_prose():
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    mixed = audit(
        build_sources([{"kind": "primary", "title": "P", "text": "A cost: 80 USD.\nPrice is $80/mo; cap is $100/yr."}]),
        ["A"], cons, [], [],
    )
    assert mixed["constraints"][0]["status"] == "unknown"
    unrelated = audit(
        build_sources([{"kind": "primary", "title": "P", "text": "A cost: 80 USD.\nMonthly billing applies.\nAnnual staff training is included."}]),
        ["A"], cons, [], [],
    )
    assert unrelated["constraints"][0]["status"] == "pass"


# --- N07: Quarantined orphan S9 row does NOT poison comparability ---
def test_n07_quarantined_row_excluded_from_comparability():
    cons = [{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}]
    srcs = build_sources([{"kind": "primary", "title": "P", "text": "A cost: 80 USD."}])
    rows = [
        {"row_id": "R1", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "period": "monthly", "source_id": "S1", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": True},
        {"row_id": "R2", "candidate": "A", "metric": "cost", "raw_value": "80", "raw_unit": "USD", "period": "annual", "source_id": "S9", "locator": "L1", "quote": "A cost: 80 USD.", "extraction_method": "text", "confirmed": False},
    ]
    ver = audit(srcs, ["A"], cons, [], [], structured_evidence=rows)
    assert ver["comparability_issues"] == []
    assert ver["constraints"][0]["status"] == "pass"
