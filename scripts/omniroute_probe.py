"""Opt-in probe of a separate, pinned, NVIDIA-only OmniRoute development instance."""
from argparse import ArgumentParser
import asyncio
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / ".dissentra" / "omniroute" / "node_modules" / "omniroute"
sys.path.insert(0, str(ROOT))
from dissentra.providers import ProviderError, Providers


def request(path, token, body=None):
    req = Request("http://127.0.0.1:20128" + path,
                  data=json.dumps(body).encode() if body else None,
                  headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urlopen(req, timeout=55 if body else 2) as response:
        return json.load(response)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--consent", action="store_true")
    parser.add_argument("--product-run", action="store_true", help="Run one additional bounded synthetic API investigation.")
    args = parser.parse_args()
    if not args.consent:
        parser.error("--consent authorizes one bounded NVIDIA developer inference request")
    version = json.loads((PACKAGE / "package.json").read_text(encoding="utf-8"))["version"]
    if version != "3.8.56":
        raise SystemExit("Install the documented OmniRoute version first.")
    node = shutil.which("node")
    route = Providers(ROOT).admit("nim_2", False)
    result = {"version": version, "local_url": "http://127.0.0.1:20128/v1",
              "requested_provider": "nvidia", "requested_model": route.model}
    token = secrets.token_urlsafe(32)
    launch_env = {key: value for key, value in os.environ.items() if key.upper() in
                 {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "COMSPEC", "SYSTEMDRIVE"}}
    with tempfile.TemporaryDirectory(prefix="dissentra-omni-", dir=ROOT / ".dissentra") as state:
        launch_env.update(DATA_DIR=state, OMNIROUTE_SERVER_HOST="127.0.0.1", NVIDIA_API_KEY=route.credential,
                          OMNIROUTE_PROVIDER_ENV_KEYS="true", OMNIROUTE_API_KEY=token,
                          REQUIRE_API_KEY="true", NEXT_TELEMETRY_DISABLED="1", OMNIROUTE_NO_UPDATE_NOTIFIER="1")
        try:
            request("/v1/models", token)
        except HTTPError:
            raise SystemExit("Port 20128 is already occupied.") from None
        except URLError:
            pass
        command = [node, str(PACKAGE / "dist" / "server.js")]
        launch_env.update(PORT="20128", HOSTNAME="127.0.0.1", OMNIROUTE_HEADLESS="1")
        with subprocess.Popen(command, cwd=state, env=launch_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
            try:
                deadline = time.monotonic() + 40
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        catalog = request("/v1/models", token)
                        result.update(discovery_status="available", discovered_count=len(catalog["data"]))
                        break
                    except (URLError, TimeoutError, ValueError):
                        time.sleep(1)
                else:
                    result.update(status="startup_blocked", exit_code=process.poll())
                    return result
                model_id = "nvidia/" + route.model
                os.environ.update(DISSENTRA_OMNI_MODEL=model_id, DISSENTRA_OMNI_KEY=token,
                                  DISSENTRA_OMNI_URL="http://127.0.0.1:20128/v1",
                                  DISSENTRA_OMNI_FREE_NVIDIA="true")
                receipt = asyncio.run(Providers(ROOT).invoke("omniroute", "Reply with the word OK.",
                                      {"probe": "ModelVerse gateway adapter"}, 160, 55))
                output = receipt.pop("output_text")
                result.update(status="live" if output else "empty", gateway_requested_route=model_id,
                              product_adapter=True, receipt=receipt)
                if args.product_run and result["status"] == "live":
                    result["product_run"] = product_run(Path(state) / "dissentra")
                    if result["product_run"]["status"] != "awaiting_review":
                        result["status"] = "product_run_incomplete"
            except ProviderError as error:
                result.update(status="product_route_error", error=error.to_dict())
            except HTTPError as error:
                result.update(status="http_error", code=error.code)
            except (URLError, ValueError, TimeoutError, KeyError) as error:
                result.update(status="unavailable", failure=type(error).__name__)
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
    return result


def product_run(data_dir):
    from fastapi.testclient import TestClient

    os.environ["DISSENTRA_DATA_DIR"] = str(data_dir)
    from dissentra.api import create_app

    with TestClient(create_app(data_dir), base_url="http://127.0.0.1") as client:
        fixture = json.loads((ROOT / "fixtures" / "procurement.json").read_text(encoding="utf-8"))
        fixture.update(mode="single", seats=["omniroute"], consent=True, max_seconds=90, max_calls=1)
        create = client.post("/v1/runs", json=fixture)
        create.raise_for_status()
        run = create.json()
        deadline = time.monotonic() + 92
        while run["status"] in {"queued", "running", "waiting"} and time.monotonic() < deadline:
            time.sleep(1)
            run = client.get("/v1/runs/" + run["id"]).json()
        return {"status": run["status"], "id": run["id"], "phase": run["phase"], "error": run["error"],
                "selected": (run["decision"] or {}).get("selected"), "invocations": run["invocations"]}


if __name__ == "__main__":
    result = main()
    evidence = ROOT / "evidence" / "modelverse-live" / "omniroute.json"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    raise SystemExit(0 if result["status"] == "live" else 1)
