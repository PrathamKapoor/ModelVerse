"""Crash an isolated ModelVerse API process at its real MCP acknowledgement boundary."""

import argparse
import asyncio
from contextlib import contextmanager
from http.client import RemoteDisconnected
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
import json
import os
import socket
import subprocess
import sys
import tempfile
import time

import uvicorn

from dissentra.blackboard import Blackboard
from dissentra.store import Store, digest, now, timestamp
from scripts.test_blackboard import ROOT, synthetic_run


class CheckpointedProvider:
    def admit(self, *_):
        return object()

    async def invoke(self, *_args, **_kwargs):
        raise AssertionError("An inference checkpoint was replayed unexpectedly.")


class ExitAfterSync(Blackboard):
    def __init__(self, root: Path, cutoff: str):
        super().__init__(root)
        self.cutoff = cutoff

    async def sync(self, run: dict) -> dict:
        receipt = await super().sync(run)
        if self.cutoff == "dossier" or self.cutoff == "review" and run.get("review"):
            # Corrupt neither store. The real server already acknowledged its append;
            # the application has not assigned or persisted the returned receipt.
            os._exit(79)
        return receipt


def serve(root: Path, cutoff: str, ready_file: Path):
    os.environ["DISSENTRA_DATA_DIR"] = str(root)
    from dissentra.api import create_app

    app = create_app(root, providers=CheckpointedProvider(), blackboard=ExitAfterSync(root, cutoff))
    server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))

    @app.post("/_fixture/shutdown")
    async def shutdown_fixture():
        server.should_exit = True
        return {"status": "stopping"}

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(5)
        ready_file.write_text(str(listener.getsockname()[1]), encoding="ascii")
        server.run(sockets=[listener])


def seed(root: Path) -> str:
    fixture = synthetic_run()
    spec = json.loads((ROOT / "fixtures" / "procurement.json").read_text(encoding="utf-8"))
    # F08: Align seeded request sources with stored synthetic_run sources & populate decision artifact + digests
    spec["sources"] = [
        {
            k: src[k]
            for k in ("title", "text", "kind", "identifier", "origin", "origin_basis")
            if k in src and src[k] is not None
        }
        for src in fixture["sources"]
    ]
    spec.update(consent=True, max_seconds=120, max_total_tokens=250_000, spend_cap_credits="0")
    store = Store(root)
    run, inserted = store.create(spec, fixture["sources"])
    assert inserted
    for opening in fixture["artifacts"]["openings"]:
        opening.update(reason="Synthetic completed opening.", assumptions=[], claims=[])
    decision = {**fixture["decision"], "approval_required": True}
    decision["digest"] = digest(decision)
    artifacts = {**fixture["artifacts"], "decision": decision}
    run["artifacts"] = artifacts
    run["artifact_digests"] = {name: digest(value) for name, value in artifacts.items()}
    run.update(decision=decision, verdict=decision["verdict"])
    store.save(run)
    return run["id"]


def get_json(origin: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = Request(origin + path, data=data, headers={"Content-Type": "application/json"} if data else {})
    with urlopen(request, timeout=25) as response:
        return json.load(response)


def wait_until(action, predicate, seconds=35):
    until = time.monotonic() + seconds
    value = None
    while time.monotonic() < until:
        try:
            value = action()
        except (URLError, OSError):
            time.sleep(0.1)
            continue
        if predicate(value):
            return value
        time.sleep(0.1)
    raise AssertionError(f"Condition expired, last result: {value}")


@contextmanager
def launch(root: Path, cutoff: str):
    ready = root / f"port-{cutoff}.txt"
    with (root / f"test-api-{cutoff}.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "scripts.test_irys_recovery", "--serve", str(root), cutoff, str(ready)],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        origin = None
        try:
            port = wait_until(lambda: ready.read_text(encoding="ascii"), str.isdecimal, seconds=15)
            origin = f"http://127.0.0.1:{port}"
            yield process, origin
        finally:
            if process.poll() is None:
                try:
                    if origin:
                        get_json(origin, "/_fixture/shutdown", {})
                        process.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)


def check(root: Path) -> dict:
    run_id = seed(root)
    path = f"/v1/runs/{run_id}"
    store = Store(root)
    with launch(root, "dossier") as (first, _):
        assert first.wait(timeout=35) == 79
    pending = store.get(run_id)
    assert pending["status"] == "running" and pending["irys"]["status"] == "pending"
    assert pending["irys"]["outbox_key"]
    first_packet = asyncio.run(Blackboard(root).snapshot(run_id))

    # Explicitly exercise recovery after the original model execution deadline.
    pending["deadline"] = timestamp() - 1
    store.save(pending)
    with launch(root, "review") as (second, origin):
        interrupted = wait_until(lambda: get_json(origin, path), lambda run: run["status"] == "partial")
        assert interrupted["irys"]["status"] == "pending"
        assert get_json(origin, path + "/resume", {})["status"] == "queued"
        recovered = wait_until(lambda: get_json(origin, path), lambda run: run["status"] == "awaiting_review")
        recovered_irys = recovered["irys"]
        assert recovered_irys["revision"] == first_packet["revision"]
        assert recovered_irys["packet_id"] == first_packet["packet_id"]
        assert recovered_irys["replayed"] == len(recovered_irys["events"])
        assert not recovered["invocations"]
        review = {"version": 1, "decision": "approve", "reason": "Synthetic reviewer approval."}
        try:
            get_json(origin, path + "/review", review)
        except (RemoteDisconnected, ConnectionResetError):
            assert second.wait(timeout=35) == 79
        else:
            raise AssertionError("The process returned an HTTP result despite the selected crash point.")

    pending_review = store.get(run_id)
    assert pending_review["irys"]["status"] == "pending" and pending_review["review"]["decision"] == "approve"
    review_packet = asyncio.run(Blackboard(root).snapshot(run_id))
    assert review_packet["revision"] == first_packet["revision"] + 1
    with launch(root, "never") as (_, origin):
        interrupted_review = wait_until(lambda: get_json(origin, path), lambda run: run["status"] == "partial")
        assert interrupted_review["review"] == pending_review["review"]
        get_json(origin, path + "/resume", {})
        final = wait_until(lambda: get_json(origin, path), lambda run: run["status"] == "completed")
        assert final["irys"]["packet_id"] == review_packet["packet_id"]
        assert final["review"] == pending_review["review"]
        assert not final["invocations"]
        exported = get_json(origin, path + "/export?format=irys")
        assert exported["sha256"] == review_packet["packet_id"]

    return {
        "id": "T25", "status": "pass", "timestamp": now(), "kind": "live-local-mcp-asgi-restart-with-checkpointed-inference-fixture",
        "command": "python -m scripts.test_irys_recovery",
        "conditions": ["dossier acknowledgement interrupted", "original execution deadline expired", "human review acknowledgement interrupted"],
        "dossier": {"revision": first_packet["revision"], "digest": first_packet["packet_id"], "replayed": recovered_irys["replayed"]},
        "review": {"revision": review_packet["revision"], "digest": review_packet["packet_id"], "status_after_restart": final["status"]},
        "inference_dispatches": len(final["invocations"]), "app_processes_started": 3, "abrupt_process_exits": 2,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--serve", nargs=3)
    options = parser.parse_args()
    if options.serve:
        root, cutoff, ready_file = options.serve
        serve(Path(root), cutoff, Path(ready_file))
        return
    scratch = ROOT / ".dissentra"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="irys-crash-", dir=scratch) as root:
        receipt = check(Path(root))
    if options.receipt:
        options.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("T25 passed. Both real MCP acknowledgements reconciled after an application process crash.")


if __name__ == "__main__":
    main()
