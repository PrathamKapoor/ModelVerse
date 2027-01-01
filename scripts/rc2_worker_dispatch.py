"""Hexsembly-inspired, resource-aware six-worker dispatcher for ModelVerse RC2.

Supports NVIDIA NIM (Chat Completions, including VL image_url review on nim_1/nim_3)
and Adaption Labs (Responses API, strict numbered keys ADAPTION_1_API_KEY / ADAPTION_2_API_KEY).
Never uses shared ADAPTION_API_KEY. Never writes credentials or raw secrets to disk.
"""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
import irys  # noqa: E402

NIM_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
ADAPTION_URL = "https://api.prod.adaptionlabs.ai/api/v1/responses"

PACKETS_DIR = ROOT / "engineering" / "packets" / "rc2"
HANDOFFS_DIR = ROOT / "engineering" / "handoffs" / "rc2"
LEDGER_PATH = ROOT / "engineering" / "rc2-worker-ledger.json"

ADAPTION_RATES = {
    "glm-5.2": (Decimal("1.40"), Decimal("4.40")),
    "deepseek-v4.1-flash-1017": (Decimal("0.30"), Decimal("1.20")),
}

SLOT_KEY_MAP = {
    "nim_1": ("NIM_1_API_KEY", "NVIDIA_API_KEY"),
    "nim_2": ("NIM_2_API_KEY", "NVIDIA_API_KEY"),
    "nim_3": ("NIM_3_API_KEY", "NVIDIA_API_KEY"),
    "nim_4": ("NIM_4_API_KEY", "NVIDIA_API_KEY"),
    # Strictly numbered Adaption keys only; shared ADAPTION_API_KEY is forbidden here.
    "adaption_1": ("ADAPTION_1_API_KEY",),
    "adaption_2": ("ADAPTION_2_API_KEY",),
}


def resolve_key(slot: str, keys: dict[str, str]) -> tuple[str, str]:
    candidates = SLOT_KEY_MAP[slot]
    for name in candidates:
        value = keys.get(name, "").strip()
        if value:
            return value, name
    raise RuntimeError(f"Missing required numbered credential for {slot}: {candidates}")


def estimate_cost_usd(model: str, in_tokens: int | None, out_tokens: int | None) -> str | None:
    if model not in ADAPTION_RATES or in_tokens is None or out_tokens is None:
        return None
    r_in, r_out = ADAPTION_RATES[model]
    return str(((r_in * in_tokens) + (r_out * out_tokens)) / Decimal(1_000_000))


def image_part(path_str: str) -> dict:
    p = (ROOT / path_str) if not Path(path_str).is_absolute() else Path(path_str)
    if not p.is_file():
        raise FileNotFoundError(f"Review image missing: {p}")
    mime = "image/jpeg" if p.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}


def build_prompt(packet: dict) -> str:
    refs = []
    for rel in packet.get("read_only_files", []):
        fpath = ROOT / rel
        if fpath.is_file():
            content = fpath.read_text(encoding="utf-8", errors="replace")
            max_chars = int(packet.get("max_ref_chars_per_file", 10000))
            if len(content) > max_chars:
                content = content[:max_chars] + "\n...[truncated]..."
            refs.append(f"### FILE: {rel}\n{content}")
    header = {
        k: packet[k]
        for k in (
            "task_id",
            "base_sha",
            "dependency",
            "goal",
            "constraints",
            "allowed_files",
            "output_schema",
            "acceptance_gate",
        )
        if k in packet
    }
    return (
        "You are a specialist worker in the ModelVerse 1.0 RC2 autonomous engineering campaign "
        "(orchestrator: principal agent). You have no shell or filesystem access; return only "
        "concrete, actionable output matching output_schema. Do not claim execution or invent metrics.\n\n"
        f"TASK PACKET:\n{json.dumps(header, indent=2)}\n\n"
        f"ADDITIONAL CONTEXT:\n{packet.get('context_notes', '')}\n\n"
        + ("\n\n".join(refs) if refs else "")
    )


def call_worker(packet_name: str, models: dict[str, str], keys: dict[str, str]) -> dict:
    packet_path = PACKETS_DIR / f"{packet_name}.json"
    packet = json.loads(packet_path.read_text(encoding="utf-8-sig"))
    slot = packet["assigned_worker"]
    model = models[slot]
    api_key, key_source = resolve_key(slot, keys)
    prompt_text = build_prompt(packet)
    context_hash = sha256(prompt_text.encode("utf-8")).hexdigest()
    timeout = int(packet.get("time_budget", 120))
    max_tokens = int(packet.get("inference_budget", 2400))

    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()

    record = {
        "task_id": packet["task_id"],
        "packet": packet_name,
        "slot": slot,
        "account_ref": key_source,
        "requested_model": model,
        "effective_model": None,
        "started_at": started_at,
        "completed_at": None,
        "latency_seconds": None,
        "http_status": None,
        "status": "failed",
        "finish": None,
        "input_tokens": None,
        "output_tokens": None,
        "provider_reported_usd": None,
        "estimated_tariff_usd": None,
        "context_sha256": context_hash,
        "output_sha256": None,
        "image_count": len(packet.get("images", [])),
    }

    output_text = None
    try:
        if slot.startswith("adaption_"):
            body = {
                "model": model,
                "instructions": packet.get(
                    "system_prompt",
                    "Respond concisely, concretely, and strictly in the requested schema. No fluff.",
                ),
                "input": prompt_text,
                "max_output_tokens": max_tokens,
                "store": False,
                "tools": [],
            }
            url = ADAPTION_URL
        else:
            images = packet.get("images", [])
            if images:
                user_content = [{"type": "text", "text": prompt_text}]
                for img in images:
                    user_content.append(image_part(img))
            else:
                user_content = prompt_text
            body = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": packet.get(
                            "system_prompt",
                            "Respond concisely, concretely, and strictly in the requested schema.",
                        ),
                    },
                    {"role": "user", "content": user_content},
                ],
                "max_tokens": max_tokens,
                "stream": False,
            }
            if slot in {"nim_2", "nim_3", "nim_1"} and packet.get("disable_thinking", True):
                body["chat_template_kwargs"] = {"enable_thinking": False}
            url = NIM_URL

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            record["http_status"] = resp.status
            data = json.load(resp)

        record["effective_model"] = data.get("model")
        usage = data.get("usage") or {}
        if slot.startswith("adaption_"):
            output_text = "".join(
                part.get("text", "")
                for item in data.get("output", [])
                if item.get("type") == "message"
                for part in item.get("content", [])
                if part.get("type") == "output_text"
            )
            record["input_tokens"] = usage.get("input_tokens")
            record["output_tokens"] = usage.get("output_tokens")
            record["finish"] = data.get("status")
            reported_cost = usage.get("cost")
            if isinstance(reported_cost, (int, float)):
                record["provider_reported_usd"] = str(reported_cost)
            record["estimated_tariff_usd"] = estimate_cost_usd(
                model, record["input_tokens"], record["output_tokens"]
            )
        else:
            choice = data["choices"][0]
            output_text = choice["message"].get("content")
            record["input_tokens"] = usage.get("prompt_tokens")
            record["output_tokens"] = usage.get("completion_tokens")
            record["finish"] = choice.get("finish_reason")

        if output_text and api_key in output_text:
            raise RuntimeError("Redacted output containing credential material")
        if output_text:
            record["output_sha256"] = sha256(output_text.encode("utf-8")).hexdigest()
            record["status"] = "candidate"
        else:
            record["status"] = "empty"

    except urllib.error.HTTPError as err:
        record["http_status"] = err.code
        record["status"] = "http_error"
        record["error"] = f"HTTP {err.code}"
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = type(exc).__name__

    record["latency_seconds"] = round(time.monotonic() - t0, 2)
    record["completed_at"] = datetime.now(timezone.utc).isoformat()

    HANDOFFS_DIR.mkdir(parents=True, exist_ok=True)
    handoff = {**record, "output": output_text}
    (HANDOFFS_DIR / f"{packet_name}.json").write_text(
        json.dumps(handoff, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[{slot}] {packet_name}: {record['status']} ({record['latency_seconds']}s, "
        f"finish={record['finish']}, in={record['input_tokens']}, out={record['output_tokens']}, "
        f"usd={record['provider_reported_usd']})",
        flush=True,
    )
    return record


def update_ledger(records: list[dict]) -> None:
    if LEDGER_PATH.is_file():
        ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    else:
        ledger = {
            "campaign": "ModelVerse 1.0 RC2 — The Decision Factory",
            "orchestrator": "Gemini 4 Helium High",
            "policy": "Numbered keys only; shared ADAPTION_API_KEY prohibited; secrets redacted.",
            "requests": [],
        }
    ledger["requests"].extend(records)
    ledger["updated_at"] = datetime.now(timezone.utc).isoformat()
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2), encoding="utf-8")


def main(argv: list[str]) -> int:
    global PACKETS_DIR, HANDOFFS_DIR, LEDGER_PATH
    if argv[:1] == ["--campaign"] and len(argv) >= 2:
        camp = argv[1]
        PACKETS_DIR = ROOT / "engineering" / "packets" / camp
        HANDOFFS_DIR = ROOT / "engineering" / "handoffs" / camp
        LEDGER_PATH = ROOT / "engineering" / f"{camp}-worker-ledger.json"
        argv = argv[2:]
    if not argv:
        print("Usage: python scripts/rc2_worker_dispatch.py [--campaign rc3] <packet1> [packet2 ...]")
        return 2
    models, _ = irys.load_models()
    keys = irys.load_keys()
    # One worker per slot max concurrency across up to 6 slots
    results = []
    with ThreadPoolExecutor(max_workers=min(6, len(argv))) as pool:
        futures = {pool.submit(call_worker, name, models, keys): name for name in argv}
        for fut in as_completed(futures):
            results.append(fut.result())
    update_ledger(results)
    ok = sum(1 for r in results if r["status"] == "candidate")
    print(f"Dispatched {len(results)} packets; {ok} succeeded.", flush=True)
    return 0 if ok > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
