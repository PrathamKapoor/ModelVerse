import asyncio
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import sqlite3

import httpx
import pytest

from dissentra import providers as provider_module
from dissentra.api import create_app
from dissentra.providers import ProviderError, Providers
from dissentra.runner import Runner
from dissentra.store import Store
from dissentra.usage import UsageLedger
from fastapi.testclient import TestClient
from modelverse.state import backup, restore
from test_runner import FakeBlackboard, FakeProviders, create


def test_account_ledger_serializes_concurrent_admission_and_keeps_uncertainty(tmp_path):
    store = Store(tmp_path)
    policy = {"MODELVERSE_METERED_ACCOUNT_DAILY_CREDITS":"0.10",
              "MODELVERSE_METERED_GLOBAL_DAILY_CREDITS":"0.14"}
    ledger = UsageLedger(store, policy)
    def reserve(index):
        try:
            ledger.reserve(str(index), "adaption_1", Decimal("0.06"), day="2027-01-01")
            return str(index)
        except ProviderError as exc:
            assert exc.code == "daily_credit_cap"
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        reservations = [result for result in pool.map(reserve, range(2)) if result is not None]
    assert len(reservations) == 1
    ledger.settle(reservations[0], None)
    ledger.reserve("second-account", "adaption_2", Decimal("0.06"), day="2027-01-01")
    with pytest.raises(ProviderError):
        ledger.reserve("global-blocked", "third-account", Decimal("0.03"), day="2027-01-01")
    ledger.settle("second-account", "0.02")
    ledger.reserve("released-headroom", "third-account", Decimal("0.03"), day="2027-01-01")
    ledger.reserve("fresh-window", "adaption_1", Decimal("0.09"), day="2027-01-02")


def test_numbered_credentials_are_used_on_wire_without_receipt_or_output_leak(tmp_path, monkeypatch):
    (tmp_path / "models.toml").write_text('[models]\nadaption_1 = "glm-5.2"\nadaption_2 = "deepseek-v4.1-flash-1017"\n')
    numbered = {"glm-5.2": "test-glm-numbered-0001", "deepseek-v4.1-flash-1017": "test-deepseek-numbered-002"}
    for index, secret in enumerate(numbered.values(), 1):
        monkeypatch.setenv(f"ADAPTION_{index}_API_KEY", secret)
    monkeypatch.setenv("ADAPTION_API_KEY", "test-unused-shared-099")
    monkeypatch.setenv("MODELVERSE_ENABLE_METERED", "true")
    captured = []
    def route(request):
        body = json.loads(request.content)
        assert request.url == httpx.URL(provider_module.ADAPTION)
        assert request.headers["Authorization"] == "Bearer " + numbered[body["model"]]
        assert body["store"] is False and body["tools"] == []
        captured.append(body["model"])
        return httpx.Response(200, json={"model": body["model"], "status": "completed",
           "usage":{"input_tokens":10,"output_tokens":5,"cost":0.001},
           "output":[{"type":"message","content":[{"type":"output_text","text":"{}"}]}]})
    original = httpx.AsyncClient
    monkeypatch.setattr(provider_module.httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(route), **kw))
    async def scenario():
        providers = Providers(tmp_path)
        results = await asyncio.gather(*(providers.invoke(slot, "fixture", {}, 128, 1, allow_unknown_cost=True)
                           for slot in ("adaption_1", "adaption_2")))
        assert set(captured) == set(numbered)
        assert all(receipt["provider_reported_usd"] == "0.001" and receipt["cost_basis"] == "tariff_estimate" for receipt in results)
        assert {receipt["cost_credits"] for receipt in results} == {"0.000036","0.000009"}
        assert all(token not in repr(results) + repr(providers.list()) for token in numbered.values())
    asyncio.run(scenario())


def test_replay_keeps_old_approval_and_never_registers_live_run(tmp_path):
    app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        parent = client.get("/v1/replay").json()
        child = client.get("/v1/replay?version=2").json()
        assert parent["replay"] and child["replay"]
        assert parent["review"]["decision"] == "approve" and child["parent_id"] == parent["id"]
        assert child["irys"]["parent_reconciliation"]["reopened_decisions"]
        assert client.get("/v1/replay/export?version=2&format=irys").json()["replay"]
        assert client.get("/v1/replay?version=3").status_code == 404
        assert client.get("/v1/runs").json()["runs"] == []
        assert client.post(f"/v1/runs/{parent['id']}/cancel").status_code == 404


def test_malformed_origin_is_rejected_before_write(tmp_path):
    app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.post("/v1/runs", json={}, headers={"Origin": "http://["}).status_code == 403


def test_legacy_state_restore_preserves_run_and_custody_and_checks_hash(tmp_path):
    legacy = tmp_path / "legacy"
    store = Store(legacy)
    run = create(store)
    board = legacy / "irys" / "boards" / "previous-board" / "events.jsonl"
    board.parent.mkdir(parents=True)
    board.write_bytes(b'{"existing_event":"immutable"}\n')
    archive = tmp_path / "backup"
    restored = tmp_path / "restored"
    backup(legacy, archive)
    restore(archive, restored)
    assert Store(restored).get(run["id"]) == run
    assert (restored / board.relative_to(legacy)).read_bytes() == board.read_bytes()
    (archive / board.relative_to(legacy)).write_text("changed")
    with pytest.raises(ValueError, match="manifest"):
        restore(archive, tmp_path / "invalid")


def test_backup_denied_while_worker_holds_live_lease(tmp_path):
    state = tmp_path / "running"
    Store(state)
    with sqlite3.connect(state / "worker.sqlite3", timeout=0) as lease:
        lease.execute("BEGIN EXCLUSIVE")
        with pytest.raises(ValueError, match="Stop"):
            backup(state, tmp_path / "archive")


def test_deep_mode_remains_verified_and_six_seats_are_isolated(tmp_path):
    async def scenario():
        store, provider, board = Store(tmp_path), FakeProviders(), FakeBlackboard()
        run = create(store, mode="deep", seats=["nim_1","nim_2","nim_3","nim_4","nim_1","nim_3"], max_calls=24)
        await Runner(store, provider, board).execute(run)
        saved = store.get(run["id"])
        assert saved["irys"]["status"] == "synced",saved["error"]
        assert len(saved["artifacts"]["openings"]) == 6
        assert saved["artifacts"]["verification"]["second_pass"]["status"] == "no_material_unresolved_claims"
    asyncio.run(scenario())


def test_truncated_provider_output_is_never_a_checkpoint(tmp_path):
    class Truncated(FakeProviders):
        async def invoke(self, *args, **kwargs):
            return {**await super().invoke(*args, **kwargs), "finish": "incomplete"}

    async def scenario():
        store, provider = Store(tmp_path), Truncated()
        run = create(store, mode="single", seats=["nim_2"], max_calls=1)
        await Runner(store, provider, FakeBlackboard()).execute(run)
        saved = store.get(run["id"])
        assert saved["invocations"][0]["status"] == "invalid_output"
        assert saved["invocations"][0]["usage"]["output_tokens"] == 25
        assert not saved["checkpoints"] and saved["decision"] is None
    asyncio.run(scenario())


def test_ambiguous_metered_failure_dispatches_once(tmp_path):
    class Ambiguous(FakeProviders):
        def admit(self, *_):
            from types import SimpleNamespace
            return SimpleNamespace(model="fixture", provider="fixture", account_ref="metered-fixture")

        def estimated_cost(self, *_):
            return Decimal("0.001")

        async def invoke(self, *args, **kwargs):
            self.requests.append("dispatch")
            raise ProviderError("provider_unavailable", "Controlled ambiguous outcome.")

    async def scenario():
        store, provider = Store(tmp_path), Ambiguous()
        run = create(store, mode="single", seats=["adaption_1"], max_calls=2,
                     allow_unknown_cost=True, spend_cap_credits="0.02")
        await Runner(store, provider, FakeBlackboard()).execute(run)
        saved = store.get(run["id"])
        assert provider.requests == ["dispatch"]
        assert saved["invocations"][0]["status"] == "unknown"
        with TestClient(create_app(tmp_path, providers=provider, blackboard=FakeBlackboard()),
                        base_url="http://127.0.0.1") as client:
            response = client.post(f"/v1/runs/{run['id']}/resume")
            assert response.status_code == 409 and "unknown outcome" in response.json()["detail"]
    asyncio.run(scenario())
