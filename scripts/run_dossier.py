"""Run an explicit checked-in dossier against the local ModelVerse service."""
from argparse import ArgumentParser
import json
from pathlib import Path
from uuid import uuid4

import httpx


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--consent", action="store_true", help="Send this corpus to its configured model routes.")
    args = parser.parse_args()
    if not args.consent:
        parser.error("Inspect the fixture, then supply --consent to authorize remote inference.")
    data = json.loads(args.fixture.read_text(encoding="utf-8-sig"))
    data["consent"] = True
    base = f"http://127.0.0.1:{args.port}"
    with httpx.Client(base_url=base, trust_env=False, timeout=15) as client:
        response = client.post("/v1/runs", json=data, headers={"Idempotency-Key": uuid4().hex})
        response.raise_for_status()
    run = response.json()
    print(json.dumps({"id": run["id"], "status": run["status"], "endpoint": base + "/v1/runs/" + run["id"]}))


if __name__ == "__main__":
    main()
