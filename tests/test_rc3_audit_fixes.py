"""Comprehensive RC3 regression suite verifying independent audit findings F01-F08."""
from __future__ import annotations

import asyncio
from decimal import Decimal
import json
from pathlib import Path

import pytest

from dissentra.quorum import audit, build_sources, decide, measurement_rows, origin_audit, publication_id
from dissentra.runner import Runner
from dissentra.store import Store, digest
from test_api import make_client, payload, terminal
from test_runner import FakeBlackboard, FakeProviders, create


# --- F01: Case-sensitive unit symbols & whitelisted Decimal SI conversion ---
def test_f01_mw_vs_megawatt_and_exact_si_matrix():
    sources = build_sources([
        {"title": "Lab", "kind": "primary", "text": "Delta power: 4 MW."},
    ])
    res = audit(sources, ["Delta"], [{"metric": "power", "op": "<=", "value": 5, "unit": "mW"}], [], [])
    assert res["constraints"][0]["status"] == "fail"
    assert res["excluded"] == ["Delta"]

    # Reverse: 4 mW <= 5 MW must pass!
    src_rev = build_sources([{"title": "Lab", "kind": "primary", "text": "Delta power: 4 mW."}])
    res_rev = audit(src_rev, ["Delta"], [{"metric": "power", "op": "<=", "value": 5, "unit": "MW"}], [], [])
    assert res_rev["constraints"][0]["status"] == "pass"
    assert res_rev["eligible"] == ["Delta"]

    # Expanded exact SI stress matrix (>=384 cross-scale + >=96 same-unit controls)
    families = [
        ("power", [("nW", Decimal("1e-9")), ("uW", Decimal("1e-6")), ("mW", Decimal("1e-3")), ("W", Decimal("1")),
                   ("kW", Decimal("1e3")), ("MW", Decimal("1e6")), ("GW", Decimal("1e9"))]),
        ("freq", [("Hz", Decimal("1")), ("kHz", Decimal("1e3")), ("MHz", Decimal("1e6")), ("GHz", Decimal("1e9"))]),
        ("length", [("mm", Decimal("1e-3")), ("cm", Decimal("1e-2")), ("m", Decimal("1")), ("km", Decimal("1e3"))]),
        ("bytes_si", [("B", Decimal("1")), ("kB", Decimal("1e3")), ("MB", Decimal("1e6")), ("GB", Decimal("1e9"))]),
        ("mass", [("mg", Decimal("1e-3")), ("g", Decimal("1")), ("kg", Decimal("1e3"))]),
        ("voltage", [("mV", Decimal("1e-3")), ("V", Decimal("1")), ("kV", Decimal("1e3"))]),
        ("bytes_iec", [("KiB", Decimal("1024")), ("MiB", Decimal(1024**2)), ("GiB", Decimal(1024**3)), ("TiB", Decimal(1024**4))]),
    ]
    false_accepts = 0
    cross_checked = 0
    same_checked = 0
    for dim, units in families:
        for u_val, f_val in units:
            for u_lim, f_lim in units:
                for mag in (1, 4, 5, 10):
                    s = build_sources([{"title": "Lab", "kind": "primary", "text": f"Delta {dim}: {mag} {u_val}."}])
                    r = audit(s, ["Delta"], [{"metric": dim, "op": "<=", "value": 5, "unit": u_lim}], [], [])
                    expected_pass = (Decimal(mag) * f_val) <= (Decimal(5) * f_lim)
                    actual = r["constraints"][0]["status"]
                    if not expected_pass and actual == "pass":
                        false_accepts += 1
                    if u_val == u_lim:
                        assert actual == ("pass" if expected_pass else "fail")
                        same_checked += 1
                    else:
                        cross_checked += 1
    assert cross_checked >= 384 and same_checked >= 96 and false_accepts == 0

    # Invalid lowercase '4 mw' must NOT match '5 MW'
    bad_case = build_sources([{"title": "Lab", "kind": "primary", "text": "Delta power: 4 mw."}])
    rows = measurement_rows(bad_case, "Delta", {"metric": "power", "op": "<=", "value": 5, "unit": "MW"})
    assert rows == []


# --- F02: Canonical DOI identity across URL, prefix, and bare formats ---
def test_f02_doi_aliases_unify_and_distinct_stays_separate():
    assert publication_id("10.1234/ABC.567") == "doi:10.1234/abc.567"
    assert publication_id("doi:10.1234/abc.567") == "doi:10.1234/abc.567"
    assert publication_id("DOI: 10.1234/ABC.567.") == "doi:10.1234/abc.567"
    assert publication_id("https://doi.org/10.1234/ABC.567") == "doi:10.1234/abc.567"
    assert publication_id("http://dx.doi.org/10.1234/abc.567") == "doi:10.1234/abc.567"

    same = build_sources([
        {"title": "A", "kind": "report", "identifier": "https://doi.org/10.1234/XYZ", "text": "Report A."},
        {"title": "B", "kind": "report", "identifier": "doi:10.1234/xyz", "text": "Report B."},
        {"title": "C", "kind": "report", "identifier": "10.1234/XYZ", "text": "Report C."},
    ])
    origins = origin_audit(same)
    groups = {row["group"] for row in origins}
    assert len(groups) == 1 and None not in groups
    assert all(row["shared"] for row in origins)

    distinct = build_sources([
        {"title": "A", "kind": "report", "identifier": "10.1234/ONE", "origin": "Lab One", "origin_basis": "Lab One", "text": "Lab One measured A."},
        {"title": "B", "kind": "report", "identifier": "10.1234/TWO", "origin": "Lab Two", "origin_basis": "Lab Two", "text": "Lab Two measured B."},
    ])
    d_origins = origin_audit(distinct)
    assert len({r["group"] for r in d_origins}) == 2
    assert not any(r["shared"] for r in d_origins)


# --- F03: Zero automatic retries on uncertain metered dispatches ---
def test_f03_metered_failure_never_auto_retries_even_with_free_sibling(tmp_path):
    from dissentra.providers import ProviderError, Route

    class MixedProviders(FakeProviders):
        def __init__(self):
            super().__init__()
            self.routes = {
                "adaption_1": Route("adaption_1", "adaption", "glm-5.2", "http://x", "k", "metered", "adaption_1"),
                "nim_2": Route("nim_2", "nvidia", "nem", "http://x", "k", "free", None),
            }
            self.calls = []

        def admit(self, slot, allow_metered):
            return self.routes[slot]

        def estimated_cost(self, route, inp, out):
            return Decimal("0.01") if route.cost_status == "metered" else Decimal(0)

        async def invoke(self, slot, *args, **kwargs):
            self.calls.append(slot)
            if slot == "adaption_1":
                raise ProviderError("provider_unavailable", "Simulated 503 on paid call")
            await asyncio.sleep(0.05)
            return await super().invoke(slot, *args, **kwargs)

    async def scenario():
        store = Store(tmp_path)
        prov = MixedProviders()
        runner = Runner(store, prov, FakeBlackboard())
        run = create(store, mode="council", seats=["adaption_1", "nim_2"])
        run["request"]["allow_unknown_cost"] = True
        run["request"]["spend_cap_credits"] = "1.0"
        store.save(run)
        await runner.execute(run)
        paid_attempts = [r for r in store.get(run["id"])["invocations"] if r["slot"] == "adaption_1"]
        assert len(paid_attempts) == 1, f"Paid slot retried automatically! attempts={paid_attempts}"

    asyncio.run(scenario())


# --- F04: Concurrent approval & revision serialize cleanly with symmetric ancestry ---
def test_f04_concurrent_review_and_revise_preserve_lineage(tmp_path):
    import httpx
    from dissentra.api import create_app

    class PausedBoard(FakeBlackboard):
        def __init__(self):
            super().__init__()
            self.entered = asyncio.Event()
            self.release = asyncio.Event()

        async def sync(self, run):
            saved = await super().sync(run)
            self.saved = saved
            self.decision = dict(run["decision"])
            return saved

        async def snapshot(self, run_id):
            self.entered.set()
            await self.release.wait()
            return {
                "blackboard_id": self.saved["board_id"],
                "snapshot": {"records": [{"type": "decision", "status": "active", "content": json.dumps(self.decision)}]},
            }

    async def scenario():
        board = PausedBoard()
        app = create_app(tmp_path, providers=FakeProviders(), blackboard=board)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            created = (await ac.post("/v1/runs", json=payload(consent=True))).json()
            rid = created["id"]
            for _ in range(80):
                cur = (await ac.get(f"/v1/runs/{rid}")).json()
                if cur["status"] == "awaiting_review":
                    break
                await asyncio.sleep(0.05)
            assert cur["status"] == "awaiting_review"

            t_rev = asyncio.create_task(ac.post(f"/v1/runs/{rid}/review", json={"version": 1, "decision": "approve"}))
            await asyncio.wait_for(board.entered.wait(), timeout=5)
            t_child = asyncio.create_task(ac.post(f"/v1/runs/{rid}/revise", json={"version": 1, "consent": False}))
            await asyncio.sleep(0.05)
            board.release.set()
            r_rev, r_child = await asyncio.gather(t_rev, t_child)

            assert r_rev.status_code == 200
            assert r_child.status_code == 202
            parent = app.state.store.get(rid)
            child_id = r_child.json()["id"]
            assert parent["superseded_by"] == child_id
            assert app.state.store.get(child_id)["parent_id"] == rid
            await app.state.runner.shutdown()

    asyncio.run(scenario())


# --- F05: Extreme conflicting measurement preserved as unresolved/blocked ---
def test_f05_extreme_conflicting_measurement_blocks():
    for big in ("10000000000000", "9999999999999"):
        src = build_sources([
            {"title": "Lab A", "kind": "primary", "text": "Delta power: 4 W."},
            {"title": "Lab B", "kind": "primary", "text": f"Delta power: {big} W."},
        ])
        res = audit(src, ["Delta"], [{"metric": "power", "op": "<=", "value": 5, "unit": "W"}], [], [])
        assert res["constraints"][0]["status"] == "unknown"
        assert len(res["constraints"][0]["evidence"]) == 2
        assert "Delta" in res["provisional"]


# --- F06: Case-insensitive candidate canonicalization on material claims ---
@pytest.mark.parametrize("cand_case", ["Delta", "delta", "DELTA"])
def test_f06_claim_candidate_case_keeps_qualified_verdict(cand_case):
    src = build_sources([{"title": "Lab", "kind": "primary", "text": "Delta power: 4 W.\nThermal fuse tripped."}])
    claims = [{
        "id": "C1", "statement": "Thermal fuse tripped.", "candidate": cand_case,
        "material": True, "links": [{"source": "S1", "locator": "L2", "quote": "Thermal fuse tripped."}],
    }]
    assessments = [{"claim_id": "C1", "source": "S1", "locator": "L2", "quote": "Thermal fuse tripped.", "semantic": "contradicted", "reason": "Contradicted."}]
    ver = audit(src, ["Delta"], [{"metric": "power", "op": "<=", "value": 5, "unit": "W"}], claims, assessments)
    dec = decide(ver, [{"position": "Delta", "reason": "Fits"}], {"experiments": []}, 1)
    assert dec["verdict"] == "qualified"
    assert dec["selected"] == "Delta"


# --- F07: Pending Blackboard approval sync bypasses provider admission ---
def test_f07_persistence_only_resume_syncs_without_credentials(tmp_path):
    from dissentra.providers import ProviderError

    class NoCredsProvider(FakeProviders):
        def admit(self, slot, allow_metered):
            raise ProviderError("credentials_missing", "No keys configured")

    with make_client(tmp_path, providers=FakeProviders()) as client:
        created = client.post("/v1/runs", json=payload(consent=True)).json()
        ready = terminal(client, created["id"], "awaiting_review")
        store = client.app.state.store
        saved = store.get(ready["id"])
        saved["review"] = {"version": 1, "decision": "approve", "time": "2027-01-01T00:00:00+00:00", "dossier_digest": saved["decision"]["digest"]}
        saved["irys"]["status"] = "pending"
        saved["status"] = "partial"
        saved["error"] = {"code": "irys_pending", "message": "Blackboard ack pending."}
        store.save(saved)

    with make_client(tmp_path, providers=NoCredsProvider()) as client2:
        res = client2.post(f"/v1/runs/{ready['id']}/resume", json={})
        assert res.status_code == 200
        done = terminal(client2, ready["id"], "completed")
        assert done["irys"]["status"] == "synced"
        assert done["review"]["decision"] == "approve"


# --- F08: Aligned recovery seed passes; inconsistent negative control stays 409 ---
def test_f08_recovery_seed_consistent_and_negative_control_rejected(tmp_path):
    from scripts.test_irys_recovery import seed
    from dissentra.api import verify_record_consistency

    run_id = seed(root=tmp_path)
    run = Store(tmp_path).get(run_id)
    run["irys"]["status"] = "synced"
    assert verify_record_consistency(run) is True

    # Negative control: 3 requested vs 4 stored sources must fail consistency
    tampered = json.loads(json.dumps(run))
    tampered["request"]["sources"] = tampered["request"]["sources"][:3]
    assert verify_record_consistency(tampered) is False


# --- F03 (permutation): both completion orders keep metered attempts == 1 ---
@pytest.mark.parametrize("free_delay,paid_delay", [(0.0, 0.08), (0.08, 0.0)])
def test_f03_metered_completion_order_permutations_never_retry(tmp_path, free_delay, paid_delay):
    from dissentra.providers import ProviderError, Route

    class OrderedProviders(FakeProviders):
        def __init__(self):
            super().__init__()
            self.routes = {
                "adaption_1": Route("adaption_1", "adaption", "glm-5.2", "http://x", "k", "metered", "adaption_1"),
                "nim_2": Route("nim_2", "nvidia", "nem", "http://x", "k", "free", None),
            }

        def admit(self, slot, allow_metered):
            return self.routes[slot]

        def estimated_cost(self, route, inp, out):
            return Decimal("0.01") if route.cost_status == "metered" else Decimal(0)

        async def invoke(self, slot, *args, **kwargs):
            if slot == "adaption_1":
                await asyncio.sleep(paid_delay)
                raise ProviderError("provider_unavailable", "Simulated unknown paid error")
            await asyncio.sleep(free_delay)
            return await super().invoke(slot, *args, **kwargs)

    async def scenario():
        store = Store(tmp_path)
        runner = Runner(store, OrderedProviders(), FakeBlackboard())
        run = create(store, mode="council", seats=["adaption_1", "nim_2"])
        run["request"]["allow_unknown_cost"] = True
        run["request"]["spend_cap_credits"] = "1.0"
        store.save(run)
        await runner.execute(run)
        paid_attempts = [r for r in store.get(run["id"])["invocations"] if r["slot"] == "adaption_1"]
        assert len(paid_attempts) == 1

    asyncio.run(scenario())


# --- F11: Static replay checker rejects inert JS stub and empty HTML shell ---
def test_f11_static_replay_checker_rejects_corrupt_bundles(tmp_path):
    from scripts.build_static_replay import REQUIRED_CLIPS, verify_outputs

    def scaffold(root: Path) -> None:
        (root / "docs" / "assets").mkdir(parents=True)
        (root / "docs" / "media").mkdir(parents=True)
        (root / "submission" / "replay" / "media").mkdir(parents=True)
        (root / "docs" / ".nojekyll").write_bytes(b"")
        (root / "docs" / "index.html").write_text(
            '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>ModelVerse</title><link rel="stylesheet" href="./assets/app.css"></head>'
            '<body><div id="root"></div><script src="./assets/app.js"></script>'
            + ("<!-- pad -->" * 30)
            + "</body></html>",
            encoding="utf-8",
        )
        (root / "docs" / "assets" / "app.js").write_text(
            "// ModelVerse Why did this approval reopen " + ("x" * 105_000), encoding="utf-8"
        )
        (root / "docs" / "assets" / "app.css").write_text("body{color:#171717}" + (" " * 12_000), encoding="utf-8")
        (root / "submission" / "replay" / "index.html").write_text(
            '<html><body><div id="root"></div><script>// ModelVerse Why did this approval reopen '
            + ("x" * 160_000)
            + "</script></body></html>",
            encoding="utf-8",
        )
        (root / "docs" / "media" / "manifest.json").write_text(json.dumps([{"clip": "intake"}]), encoding="utf-8")
        for base in (root / "docs" / "media", root / "submission" / "replay" / "media"):
            for clip in REQUIRED_CLIPS:
                for ext in (".mp4", ".webm", "-poster.webp"):
                    (base / f"{clip}{ext}").write_bytes(b"\x00" * 1200)

    # Known-good synthetic copy passes
    good = tmp_path / "good"
    scaffold(good)
    verify_outputs(root=good, check_data=False)

    # Negative control 1: inert JS stub fails
    inert = tmp_path / "inert"
    scaffold(inert)
    (inert / "docs" / "assets" / "app.js").write_text("console.log('noop');", encoding="utf-8")
    with pytest.raises(SystemExit):
        verify_outputs(root=inert, check_data=False)

    # Negative control 2: empty HTML shell fails
    shell = tmp_path / "shell"
    scaffold(shell)
    (shell / "submission" / "replay" / "index.html").write_text(
        '<html><title>ModelVerse</title><body><div id="root"></div></body></html>' + (" " * 500),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        verify_outputs(root=shell, check_data=False)


# --- F12: Independent feasibility metric separates feasible-nonpreferred vs failed candidate ---
def test_f12_benchmark_compliance_is_independent_of_expected_candidate():
    from scripts.benchmark import score

    base_run = {
        "id": "r1", "mode": "single", "status": "completed",
        "request": {"candidates": ["Aster", "Bram", "Cinder", "Delta"]},
        "artifacts": {}, "invocations": [], "irys": {},
    }
    # Feasible nonpreferred candidate passes compliance (1/1) while failing expected-match correctness (0/1)
    alt = score({**base_run, "decision": {"selected": "Delta", "verdict": "supported"}}, 1.0, "test")
    assert alt["correctness"] == {"count": 0, "total": 1}
    assert alt["constraint_compliance"] == {"count": 1, "total": 1}

    # Known constraint-failing candidate fails both
    bad = score({**base_run, "decision": {"selected": "Aster", "verdict": "supported"}}, 1.0, "test")
    assert bad["correctness"] == {"count": 0, "total": 1}
    assert bad["constraint_compliance"] == {"count": 0, "total": 1}

    # Hallucinated candidate outside label set fails both
    fake = score({**base_run, "decision": {"selected": "GhostVendor", "verdict": "supported"}}, 1.0, "test")
    assert fake["correctness"] == {"count": 0, "total": 1}
    assert fake["constraint_compliance"] == {"count": 0, "total": 1}
