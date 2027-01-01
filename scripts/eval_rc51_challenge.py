"""RC5.1 E-R5-13: Matched 6-case comparative evaluation runner.

Compares on the IDENTICAL frozen 6-case corpus:
  1. deterministic_quorum (0 LLM calls, local Quorum rules)
  2. single (1-seat live NVIDIA free route via local loopback API)
  3. council (3-seat live NVIDIA free route via local loopback API — discloses shared model family!)
  4. adaptive (deterministic-first, escalates only on unresolved ambiguity)

Never fabricates AI baselines or treats constant-Alpha as a model.
Usage:
  python -m scripts.eval_rc51_challenge --case-limit 6
  python -m scripts.eval_rc51_challenge --live-consent --case-limit 6
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile
import time

import httpx

from dissentra.api import create_app
from dissentra.providers import Providers
from dissentra.quorum import audit, build_sources, decide
from scripts.eval_rc5_challenge import CHALLENGE_CASES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "rc51-challenge-report.json"


async def _poll_terminal(client: httpx.AsyncClient, run_id: str, timeout_s: float = 120.0) -> dict:
    deadline = time.monotonic() + timeout_s
    cur: dict = {}
    while time.monotonic() < deadline:
        resp = await client.get(f"/v1/runs/{run_id}")
        cur = resp.json()
        if cur.get("status") not in {"queued", "running", "waiting"}:
            return cur
        await asyncio.sleep(0.25)
    return cur


def _eval_deterministic(cases: list[dict]) -> list[dict]:
    rows = []
    for case in cases:
        t0 = time.monotonic()
        srcs = build_sources(case["sources"])
        ver = audit(srcs, case["candidates"], case["constraints"], [], [], structured_evidence=case["structured_evidence"])
        elig = ver["eligible"]
        pos = [{"position": elig[0]}] if len(elig) == 1 else []
        dec = decide(ver, pos, {}, 1)
        elapsed_ms = round((time.monotonic() - t0) * 1000, 2)
        rows.append({
            "case_id": case["id"],
            "arm": "deterministic_quorum",
            "status": "blocked" if dec["verdict"] == "blocked" else "awaiting_review",
            "selected": dec["selected"],
            "expected_selected": case["expected_selected"],
            "exact_match": dec["selected"] == case["expected_selected"],
            "false_advance": case["expected_selected"] is None and dec["selected"] is not None,
            "false_rejection": case["expected_selected"] is not None and dec["selected"] is None,
            "correct_abstention": case["expected_selected"] is None and dec["selected"] is None,
            "llm_calls": 0,
            "effective_models": [],
            "elapsed_ms": elapsed_ms,
            "estimated_cost_usd": "0",
            "error": None,
        })
    return rows


NEUTRAL_OBJECTIVE = "Evaluate the candidates strictly against the supplied evidence and hard constraints. Report the supported selection or abstain when unresolved."


async def _eval_live_arms(cases: list[dict], live_consent: bool) -> tuple[list[dict], dict]:
    if not live_consent:
        return [], {"status": "not_run", "reason": "Pass --live-consent to run matched live free NVIDIA routes."}
    providers = Providers(ROOT)
    available = [r for r in providers.list() if r.get("status") == "configured" and r.get("cost_status") == "free"]
    single_slot = next((r["id"] for r in available if r["id"] == "nim_2"), available[0]["id"] if available else None)
    council_slots = [r["id"] for r in available if r["id"] in {"nim_2", "nim_3", "nim_4"}][:3]
    if not single_slot or len(council_slots) < 3:
        return [], {
            "status": "blocked",
            "reason": f"Need >=3 configured free routes for matched live run; found {len(available)} ({[r['id'] for r in available]}).",
        }

    # Lightweight in-process fake board so evaluation measures model arms without mutating production boards
    class EvalBoard:
        async def inspect(self):
            return {"status": "unavailable", "version": None, "tools": [], "error": "eval_isolated"}

        async def sync(self, run):
            return {"status": "synced", "board_id": f"eval-{run['id'][:12]}", "revision": 1}

    rows: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="mv51-eval-") as td:
        app = create_app(Path(td), providers=providers, blackboard=EvalBoard())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1", timeout=150) as ac:
            for case in cases:
                for arm, mode, seats in (
                    ("single_live", "single", [single_slot]),
                    ("council_live", "council", council_slots),
                    ("adaptive_live", "adaptive", council_slots),
                ):
                    t0 = time.monotonic()
                    body = {
                        "title": f"Evaluation case {case['id'].split('-')[0]}",
                        "objective": NEUTRAL_OBJECTIVE,
                        "candidates": case["candidates"],
                        "constraints": case["constraints"],
                        "sources": case["sources"],
                        "structured_evidence": case["structured_evidence"],
                        "mode": mode,
                        "seats": seats,
                        "consent": True,
                        "max_calls": 13,
                        "max_seconds": 120,
                        "max_tokens": 900,
                        "max_total_tokens": 80000,
                        "spend_cap_credits": 0,
                        "allow_unknown_cost": False,
                        "synthetic": True,
                    }
                    resp = await ac.post("/v1/runs", json=body)
                    if resp.status_code != 202:
                        rows.append({
                            "case_id": case["id"], "arm": arm, "status": "http_error",
                            "selected": None, "expected_selected": case["expected_selected"],
                            "exact_match": False, "false_advance": False, "false_rejection": False,
                            "correct_abstention": False, "llm_calls": 0, "effective_models": [],
                            "elapsed_ms": round((time.monotonic() - t0) * 1000, 2),
                            "estimated_cost_usd": "0", "error": f"HTTP {resp.status_code}",
                        })
                        continue
                    final = await _poll_terminal(ac, resp.json()["id"], timeout_s=120.0)
                    dec = final.get("decision") or {}
                    sel = dec.get("selected")
                    invs = final.get("invocations") or []
                    eff_models = sorted({i.get("effective_model") for i in invs if i.get("effective_model")})
                    rows.append({
                        "case_id": case["id"],
                        "arm": arm,
                        "status": final.get("status"),
                        "selected": sel,
                        "expected_selected": case["expected_selected"],
                        "exact_match": sel == case["expected_selected"] and final.get("status") in {"awaiting_review", "blocked", "completed"},
                        "false_advance": case["expected_selected"] is None and sel is not None,
                        "false_rejection": case["expected_selected"] is not None and sel is None,
                        "correct_abstention": case["expected_selected"] is None and sel is None and final.get("status") in {"awaiting_review", "blocked", "completed"},
                        "llm_calls": len(invs),
                        "effective_models": eff_models,
                        "elapsed_ms": round((time.monotonic() - t0) * 1000, 2),
                        "estimated_cost_usd": "0",
                        "error": (final.get("error") or {}).get("code"),
                    })
                    print(f"[{arm}] {case['id']}: status={final.get('status')} sel={sel} exp={case['expected_selected']} calls={len(invs)} ms={rows[-1]['elapsed_ms']}", flush=True)
        await app.state.runner.shutdown()
    return rows, {"status": "completed", "single_slot": single_slot, "council_slots": council_slots}


def _summarize(rows: list[dict]) -> dict:
    by_arm: dict[str, dict] = {}
    for arm in sorted({r["arm"] for r in rows}):
        sub = [r for r in rows if r["arm"] == arm]
        c = Counter()
        for r in sub:
            c["total"] += 1
            c["exact_match"] += int(r["exact_match"])
            c["false_advance"] += int(r["false_advance"])
            c["false_rejection"] += int(r["false_rejection"])
            c["correct_abstention"] += int(r["correct_abstention"])
            c["llm_calls"] += r["llm_calls"]
            c["errors"] += int(bool(r["error"]) or r["status"] in {"failed", "partial", "http_error"})
        by_arm[arm] = dict(c)
    return by_arm


def main() -> None:
    parser = argparse.ArgumentParser(description="RC5.1 matched 6-case comparative evaluation")
    parser.add_argument("--live-consent", action="store_true", help="Authorize bounded free-route live NVIDIA calls")
    parser.add_argument("--case-limit", type=int, default=6, help="Number of frozen cases to evaluate (1..6)")
    args = parser.parse_args()
    limit = max(1, min(len(CHALLENGE_CASES), args.case_limit))
    cases = CHALLENGE_CASES[:limit]

    det_rows = _eval_deterministic(cases)
    live_rows, live_meta = asyncio.run(_eval_live_arms(cases, args.live_consent))
    all_rows = det_rows + live_rows
    report = {
        "suite": "modelverse-rc51-challenge",
        "case_limit": limit,
        "corpus_sha256": hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest(),
        "human_annotated_count": 0,
        "annotation_disclosure": "Frozen synthetic oracle labels authored from domain constraints prior to execution; zero external human annotations.",
        "live_run": live_meta,
        "summary_by_arm": _summarize(all_rows),
        "rows": all_rows,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary_by_arm"], indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
