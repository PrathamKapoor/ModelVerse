import asyncio
from copy import deepcopy
import json
from pathlib import Path

import pytest

from dissentra.runner import Runner
from dissentra.store import Store
from test_api import make_client, payload, terminal
from test_runner import FakeBlackboard, FakeProviders, create


@pytest.mark.parametrize("damage", [
    "source_text", "source_passage", "source_metadata", "verification", "decision",
    "receipt", "blocked_verdict", "brief",
])
def test_approval_refuses_inconsistent_verified_record(tmp_path, damage):
    with make_client(tmp_path) as client:
        started = client.post("/v1/runs", json=payload(consent=True)).json()
        ready = terminal(client, started["id"], "awaiting_review")
        store = client.app.state.store
        persisted = store.get(ready["id"])
        if damage == "source_text":
            persisted["sources"][2]["text"] = "Bram sustained throughput: 999 jobs/hour."
        elif damage == "source_passage":
            persisted["sources"][2]["passages"][0]["excerpt"] = "A replacement excerpt."
        elif damage == "source_metadata":
            persisted["sources"][2]["kind"] = "report"
        elif damage == "verification":
            del persisted["artifacts"]["verification"]
        elif damage == "decision":
            persisted["decision"]["selected"] = "Aster"
        elif damage == "receipt":
            persisted["irys"]["status"] = "pending"
        elif damage == "blocked_verdict":
            persisted["verdict"] = "blocked"
        elif damage == "brief":
            persisted["brief"]["candidates"] = ["Aster"]
        store.save(persisted)

        approval = client.post(f"/v1/runs/{ready['id']}/review", json={"version": 1, "decision": "approve"})
        assert approval.status_code == 409, approval.text
        assert store.get(ready["id"])["review"] is None


class PacketBoard(FakeBlackboard):
    def __init__(self):
        super().__init__()
        self.current = None

    async def sync(self, run):
        saved = await super().sync(run)
        revision = 2 if run["review"] else 1
        packet = str(revision) * 64
        self.current = {
            "blackboard_id": saved["board_id"], "immutable": True, "revision": revision, "packet_id": packet,
            "snapshot": {"id": saved["board_id"], "revision": revision, "records": [
                {"id": "decision-record", "type": "decision", "status": "active", "anchors": ["dossier"],
                 "content": json.dumps(run["decision"])},
            ]},
        }
        return {**saved, "revision": revision, "packet_id": packet}

    async def snapshot(self, run_id):
        return deepcopy(self.current)


def test_approval_checks_live_packet_and_refuses_reopened_custody(tmp_path):
    board = PacketBoard()
    with make_client(tmp_path, board=board) as client:
        created = client.post("/v1/runs", json=payload(consent=True)).json()
        ready = terminal(client, created["id"], "awaiting_review")
        board.current["snapshot"]["records"][0]["status"] = "reopened"
        endpoint = f"/v1/runs/{ready['id']}/review"
        review = {"version": 1, "decision": "approve"}
        response = client.post(endpoint, json=review)
        assert response.status_code == 409
        assert client.app.state.store.get(ready["id"])["review"] is None
        board.current["snapshot"]["records"][0]["status"] = "active"
        assert client.post(endpoint, json=review).json()["status"] == "completed"


def test_resume_stops_when_a_completed_checkpoint_changed(tmp_path):
    providers = FakeProviders()
    with make_client(tmp_path, providers=providers) as client:
        created = client.post("/v1/runs", json=payload(consent=True, max_calls=1)).json()
        run = terminal(client, created["id"], "partial")
        store = client.app.state.store
        changed = store.get(run["id"])
        changed["artifacts"]["research"]["summary"] = "A replacement summary."
        store.save(changed)
        retry = client.post(f"/v1/runs/{run['id']}/resume", json={"max_calls": 3, "extend_seconds": 20})
        assert retry.status_code == 409
        assert len(providers.requests) == 1


def test_late_provider_response_cannot_reopen_cancelled_run(tmp_path):
    class LateProvider(FakeProviders):
        def __init__(self):
            super().__init__()
            self.waiting = asyncio.Event()

        async def invoke(self, *args, **kwargs):
            self.waiting.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                return await super().invoke(*args, **kwargs)

    async def scenario():
        store, providers, board = Store(tmp_path), LateProvider(), FakeBlackboard()
        runner = Runner(store, providers, board)
        run = create(store, mode="single", seats=["nim_2"])
        runner.start(run)
        await asyncio.wait_for(providers.waiting.wait(), timeout=2)
        await runner.cancel(store.get(run["id"]))
        saved = store.get(run["id"])
        assert saved["status"] == "cancelled"
        assert [item["status"] for item in saved["invocations"]] == ["unknown"]
        assert not saved["checkpoints"] and not saved["artifacts"]

    asyncio.run(scenario())


def test_local_archive_uses_current_captures_and_binds_export_versions(tmp_path):
    with make_client(tmp_path) as client:
        parent = client.get("/v1/replay").json()
        child = client.get("/v1/replay?version=2").json()
        assert parent["id"] == "16e0b2926a3b473bbf48e03d949dca04"
        assert parent["superseded_by"] == child["id"]
        assert child["parent_id"] == parent["id"]
        assert parent["review"]["decision"] == "approve"
        assert parent["irys"]["revision"] == 67
        assert child["status"] == "blocked" and child["irys"]["revision"] == 84
        parent_export = client.get("/v1/replay/export?version=1&format=irys").json()
        child_export = client.get("/v1/replay/export?version=2&format=irys").json()
        assert parent_export["board_id"] == parent["irys"]["board_id"] and parent_export["revision"] == 68
        assert parent_export["replay_binding"]["capture"] == "after_reopening"
        assert child_export["sha256"] == child["irys"]["packet_id"]
        assert not client.get("/v1/runs").json()["runs"]


@pytest.mark.parametrize("file", ["approved.json", "approved-irys.json"])
def test_local_archive_refuses_a_changed_capture(tmp_path, monkeypatch, file):
    import dissentra.api as api

    capture_root = tmp_path / "captures"
    capture_root.mkdir()
    for item in Path(api.ROOT, "evidence", "modelverse-live").glob("*.json"):
        capture_root.joinpath(item.name).write_bytes(item.read_bytes())
    capture_root.joinpath(file).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(api, "REPLAY_DIR", capture_root, raising=False)
    with make_client(tmp_path / "data") as client:
        assert client.get("/v1/replay").status_code == 503
        assert client.get("/v1/replay/export?format=irys").status_code == 503
