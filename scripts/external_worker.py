"""Bounded external authoring, with the principal reviewing outputs before installation."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
import irys

CONTRACT = ROOT / "engineering/contracts.md"

def run(name):
    packet = ROOT / "engineering/packets" / (name + ".json")
    settings = json.loads(packet.read_text(encoding="utf-8-sig"))
    slot = settings["assigned_worker"]
    if slot not in ("nim_2", "nim_3", "nim_4"):
        raise ValueError("Authoring requires a verified free development slot")
    models, _ = irys.load_models()
    keys = irys.load_keys()
    key = keys.get(slot.upper() + "_API_KEY") or keys.get("NVIDIA_API_KEY")
    reference = "\n\n".join(
        path + "\n" + (ROOT / path).read_text(encoding="utf-8") for path in settings["read_only_files"]
    )
    prompt = ("Produce exactly one complete file in one fenced code block. "
              "Your response is a candidate artifact for integration. "
              "Do not claim access to filesystem or execution. Include a short handoff after the code. "
              "Apply the constraints in this task packet.\n" + json.dumps(settings) + "\n" + reference)
    payload = {"model":models[slot],"messages":[{"role":"user","content":prompt}],
               "max_tokens":settings["inference_budget"],"stream":False}
    if slot in ("nim_2", "nim_3"):
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    request = urllib.request.Request("https://integrate.api.nvidia.com/v1/chat/completions",
                json.dumps(payload).encode(), {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    start=time.monotonic()
    target = ROOT / "engineering/handoffs" / (name + ".json")
    result = {"task_id":settings["task_id"],"slot":slot,"requested_model":models[slot]}
    try:
        with urllib.request.urlopen(request,timeout=settings["time_budget"]) as response:
            parsed=json.load(response)
        choice=parsed["choices"][0]
        result.update(status="candidate", effective_model=parsed.get("model"),
                      usage=parsed.get("usage"), finish=choice.get("finish_reason"),
                      output=choice["message"].get("content"))
    except urllib.error.HTTPError as error:
        result.update(status="http_error", code=error.code, retry_after=error.headers.get("Retry-After"))
    except (TimeoutError, ValueError, OSError, KeyError, IndexError) as error:
        result.update(status="failed", error=type(error).__name__)
    result["latency_seconds"]=round(time.monotonic()-start,2)
    target.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(name,result["status"],result["latency_seconds"],result.get("finish"),flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run,sys.argv[1:]))
