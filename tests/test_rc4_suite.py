"""Comprehensive ModelVerse 1.0 RC4 verification suite (F03, F04 CAS/outbox, G3 PDF tables, G4 adaptive, seeded properties)."""
from __future__ import annotations

import asyncio
from decimal import Decimal
import io
import json
from pathlib import Path
import random
import sqlite3

import httpx
import pytest

from dissentra.api import create_app
from dissentra.ingestion import IngestionError, parse_pdf_upload
from dissentra.quorum import audit, build_sources, publication_id
from dissentra.runner import Runner
from dissentra.schemas import RunInput
from dissentra.store import Conflict, Store
from dissentra.usage import UsageLedger
from test_runner import FakeBlackboard, FakeProviders


# --- F04: SQL-level CAS across independent Store instances & additive migration ---
def test_rc4_sql_cas_rejects_stale_generation_across_connections(tmp_path):
    s1 = Store(tmp_path)
    s2 = Store(tmp_path)
    spec = RunInput(
        title="CAS test",
        objective="Verify transactional generation CAS across independent connections.",
        candidates=["A", "B"],
        constraints=[{"metric": "cost", "op": "<=", "value": 100, "unit": "USD"}],
        sources=[{"title": "S", "kind": "primary", "text": "A cost: 80 USD."}],
        mode="adaptive",
        seats=["nim_2"],
        consent=False,
    ).model_dump(mode="json")
    run, created = s1.create(spec, build_sources(spec["sources"]))
    assert created

    r1, g1 = s1.get_with_generation(run["id"])
    r2, g2 = s2.get_with_generation(run["id"])
    assert g1 == g2 == 1

    r1["review"] = {"version": 1, "decision": "approve", "time": "2027-01-01T00:00:00Z", "dossier_digest": "d1"}
    new_g = s1.save_if_generation(r1, g1, require_unreviewed=True, require_unsuperseded=True)
    assert new_g == 2

    # Second connection holding stale generation MUST fail with Conflict
    r2["review"] = {"version": 1, "decision": "reject", "time": "2027-01-01T00:00:01Z", "dossier_digest": "d1"}
    with pytest.raises(Conflict):
        s2.save_if_generation(r2, g2, require_unreviewed=True, require_unsuperseded=True)

    # Confirm winning review stayed intact
    assert s2.get(run["id"])["review"]["decision"] == "approve"


def test_rc4_additive_migration_adds_generation_and_outbox(tmp_path):
    db_path = tmp_path / "runs.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)")
    conn.execute("INSERT INTO runs VALUES('legacy1','2027-01-01T00:00:00Z',?)", (json.dumps({"id": "legacy1", "title": "Old"}),))
    conn.commit()
    conn.close()

    store = Store(tmp_path)
    rec, gen = store.get_with_generation("legacy1")
    assert rec["title"] == "Old" and gen == 1

    store.enqueue_outbox("op-1", "legacy1", "review_sync", "abc123")
    ops = store.list_outbox(run_id="legacy1", state="pending")
    assert len(ops) == 1 and ops[0]["attempts"] == 0
    store.update_outbox("op-1", "synced", None)
    assert store.list_outbox(run_id="legacy1", state="synced")[0]["attempts"] == 1


# --- F03: Durable dispatch-specific metered reservations ---
def test_rc4_durable_reservations_survive_restart_and_block_unknown_retry(tmp_path):
    store = Store(tmp_path)
    ledger1 = UsageLedger(store, {})
    ledger1.reserve("res-1", "adaption_1", Decimal("0.02"), run_id="run-a", attempt_key="seat-1-opening")
    ledger1.mark_dispatched("res-1")
    ledger1.settle("res-1", None, response_digest="sha-partial")

    # Simulate process restart with fresh UsageLedger reading same SQLite
    ledger2 = UsageLedger(store, {})
    assert ledger2.has_unknown_for_attempt("run-a", "seat-1-opening") is True
    assert ledger2.has_unknown_for_attempt("run-a", "seat-2-opening") is False
    summary = ledger2.summary()
    assert Decimal(summary["accounts"]["adaption_1"]["uncertain"]) == Decimal("0.02")

    # Unbilled local rejection can be released cleanly
    ledger2.reserve("res-2", "adaption_2", Decimal("0.01"), run_id="run-b", attempt_key="k1")
    ledger2.mark_failed_known("res-2")
    assert ledger2.has_unknown_for_attempt("run-b", "k1") is False


# --- G3: pdfplumber structured table + bbox extraction & explicit OCR 422 fallback ---
def test_rc4_pdfplumber_extracts_table_and_bbox(tmp_path):
    pytest.importorskip("pdfplumber")
    rl_colors = pytest.importorskip("reportlab.lib.colors")
    rl_pages = pytest.importorskip("reportlab.lib.pagesizes")
    rl_plat = pytest.importorskip("reportlab.platypus")
    buf = io.BytesIO()
    doc = rl_plat.SimpleDocTemplate(buf, pagesize=rl_pages.letter)
    tbl = rl_plat.Table([
        ["Vendor", "Metric", "Value", "Currency"],
        ["VendorA", "total cost", "1120 USD", "USD"],
        ["VendorB", "total cost", "1340 USD", "USD"],
    ])
    tbl.setStyle(rl_plat.TableStyle([("GRID", (0, 0), (-1, -1), 1, rl_colors.black)]))
    doc.build([tbl])
    pdf_bytes = buf.getvalue()

    extracted = asyncio.run(parse_pdf_upload(pdf_bytes, "vendor-quotes.pdf"))
    assert len(extracted["document_sha256"]) == 64
    assert extracted["pdf_page_starts"] == [1]
    assert len(extracted["pdf_tables"]) >= 1
    t0 = extracted["pdf_tables"][0]
    assert t0["page"] == 1 and t0["extraction_method"] == "table"
    assert isinstance(t0["bbox"], list) and len(t0["bbox"]) == 4
    joined = " ".join(" ".join(r["cells"]) for r in t0["rows"])
    assert "VendorA" in joined and "1120 USD" in joined


def test_rc4_image_only_pdf_explicitly_refuses_ocr():
    # Generate a valid blank 1-page PDF via reportlab (zero text layer -> explicit OCR refusal)
    pdf_canvas = pytest.importorskip("reportlab.pdfgen.canvas")

    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=(200, 200))
    c.rect(20, 20, 80, 80, fill=1)
    c.showPage()
    c.save()
    with pytest.raises(IngestionError) as exc_info:
        asyncio.run(parse_pdf_upload(buf.getvalue(), "scan.pdf"))
    assert exc_info.value.status_code == 422
    assert "No OCR" in str(exc_info.value)


# --- G4: Adaptive deterministic-first routing (ZERO LLM calls when structured inputs suffice) ---
def test_rc4_adaptive_zero_llm_calls_when_structured_sufficient(tmp_path):
    async def scenario():
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            body = {
                "title": "Adaptive no-key procurement",
                "objective": "Verify adaptive deterministic-first routing runs with zero model calls.",
                "candidates": ["VendorA", "VendorB"],
                "constraints": [
                    {"metric": "total cost", "op": "<=", "value": 1200, "unit": "USD"},
                    {"metric": "sustained throughput", "op": ">=", "value": 200, "unit": "jobs/hour"},
                ],
                "sources": [
                    {"title": "Primary A", "kind": "primary", "text": "VendorA total cost: 1120 USD.\nVendorA sustained throughput: 215 jobs/hour."},
                    {"title": "Primary B", "kind": "primary", "text": "VendorB total cost: 1340 USD.\nVendorB sustained throughput: 210 jobs/hour."},
                ],
                "mode": "adaptive",
                "seats": ["nim_2"],
                "consent": False,
                "max_calls": 1,
                "max_seconds": 60,
                "max_tokens": 512,
                "max_total_tokens": 10000,
                "spend_cap_credits": 0,
            }
            created = await ac.post("/v1/runs", json=body)
            assert created.status_code == 202
            rid = created.json()["id"]
            for _ in range(50):
                cur = (await ac.get(f"/v1/runs/{rid}")).json()
                if cur["status"] in {"awaiting_review", "blocked", "completed"}:
                    break
                await asyncio.sleep(0.05)
            assert cur["status"] == "awaiting_review"
            assert cur["invocations"] == [], "Adaptive deterministic route must invoke ZERO LLM calls!"
            assert cur["decision"]["selected"] == "VendorA"
            assert cur["decision"]["routing_trace"]["route_reason_code"] == "deterministic_sufficient"
            assert cur["decision"]["routing_trace"]["llm_calls_used"] == 0
            await app.state.runner.shutdown()

    asyncio.run(scenario())


def test_rc4_adaptive_blocks_when_all_infeasible_with_zero_calls(tmp_path):
    async def scenario():
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            body = {
                "title": "Adaptive infeasible block",
                "objective": "Verify adaptive never approves when all candidates violate hard limits.",
                "candidates": ["VendorA"],
                "constraints": [{"metric": "power", "op": "<=", "value": 5, "unit": "mW"}],
                "sources": [{"title": "Lab", "kind": "primary", "text": "VendorA power: 4 MW."}],
                "mode": "adaptive",
                "seats": ["nim_2"],
                "consent": False,
            }
            created = await ac.post("/v1/runs", json=body)
            assert created.status_code == 202
            rid = created.json()["id"]
            for _ in range(50):
                cur = (await ac.get(f"/v1/runs/{rid}")).json()
                if cur["status"] in {"awaiting_review", "blocked"}:
                    break
                await asyncio.sleep(0.05)
            assert cur["status"] == "blocked"
            assert cur["decision"]["selected"] is None
            assert cur["invocations"] == []
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- Seeded pure-Python property tests (ARM64 Smart App Control replacement for hypothesis._native) ---
def test_rc4_seeded_property_invariants():
    rng = random.Random(20270101)
    scales = [
        ("power", [("nW", Decimal("1e-9")), ("uW", Decimal("1e-6")), ("mW", Decimal("1e-3")), ("W", Decimal("1")),
                   ("kW", Decimal("1e3")), ("MW", Decimal("1e6")), ("GW", Decimal("1e9"))]),
        ("length", [("mm", Decimal("1e-3")), ("cm", Decimal("1e-2")), ("m", Decimal("1")), ("km", Decimal("1e3"))]),
        ("mass", [("mg", Decimal("1e-3")), ("g", Decimal("1")), ("kg", Decimal("1e3"))]),
    ]
    for _ in range(250):
        dim, units = rng.choice(scales)
        u_val, f_val = rng.choice(units)
        u_lim, f_lim = rng.choice(units)
        mag = Decimal(rng.randint(1, 999)) / Decimal(rng.choice([1, 2, 10]))
        lim = Decimal(rng.randint(1, 500))
        op = rng.choice(["<=", ">=", "=="])
        src = build_sources([{"title": "Lab", "kind": "primary", "text": f"Delta {dim}: {mag} {u_val}."}])
        res = audit(src, ["Delta"], [{"metric": dim, "op": op, "value": float(lim), "unit": u_lim}], [], [])
        actual = res["constraints"][0]["status"]
        v_base = mag * f_val
        l_base = lim * f_lim
        expected_ok = (v_base <= l_base) if op == "<=" else (v_base >= l_base) if op == ">=" else (v_base == l_base)
        assert actual == ("pass" if expected_ok else "fail")

    # DOI prefix/casing invariance
    for _ in range(50):
        suffix = f"{rng.randint(1000,9999)}/{rng.choice(['ABC','xyz','Doc.1'])}.{rng.randint(1,99)}"
        forms = [
            f"10.{suffix}",
            f"doi:10.{suffix}",
            f"DOI: 10.{suffix}.",
            f"https://doi.org/10.{suffix}",
            f"http://dx.doi.org/10.{suffix}",
        ]
        assert len({publication_id(f) for f in forms}) == 1
