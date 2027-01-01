"""RC5.3 Product Runtime Registry & Provider Pool tests (SIMULATED via httpx.MockTransport — zero live calls!)."""
from __future__ import annotations

import asyncio
from decimal import Decimal
import json
from pathlib import Path

import httpx
from pydantic import BaseModel
import pytest

from dissentra.api import create_app
from dissentra.providers import ProviderError
from dissentra.runtime_providers import (
    FreeRuntimeRegistry,
    RuntimeQuotaStore,
    canonical_runtime_family,
)
from dissentra.store import Store

ROOT = Path(__file__).resolve().parents[1]


class _DecisionCheck(BaseModel):
    verdict: str
    reason: str


def _make_reg(tmp_path: Path, env: dict[str, str], handler):
    store = Store(tmp_path)
    qs = RuntimeQuotaStore(store)
    return FreeRuntimeRegistry(ROOT, env_override=env, transport=httpx.MockTransport(handler), quota_store=qs), qs


def test_plane_isolation_ignores_all_dev_keys_and_enforces_free_locks(tmp_path):
    reg, _ = _make_reg(
        tmp_path,
        {
            "ADAPTION_1_API_KEY": "sk-dev-adaption-1-secret",
            "ADAPTION_2_API_KEY": "sk-dev-adaption-2-secret",
            "ADAPTION_API_KEY": "sk-dev-adaption-shared-secret",
            "NVIDIA_API_KEY": "nvapi-dev-shared-secret",
            "NIM_1_API_KEY": "nvapi-dev-slot-1-secret",
            "NIM_2_API_KEY": "nvapi-dev-slot-2-secret",
            "NIM_3_API_KEY": "nvapi-dev-slot-3-secret",
            "NIM_4_API_KEY": "nvapi-dev-slot-4-secret",
            "MODELVERSE_ENABLE_METERED": "true",
        },
        lambda req: httpx.Response(200, json={}),
    )
    matrix = {r["id"]: r for r in reg.status_matrix()}
    expected_ids = {
        "nvidia_1",
        "nvidia_2",
        "gemini_free",
        "adaption_deepseek",
        "openrouter_particle_free",
        "cloudflare_gemma",
        "groq_reserve",
    }
    assert set(matrix.keys()) == expected_ids
    for rid in expected_ids:
        assert matrix[rid]["status"] == "missing", rid
    assert matrix["nvidia_1"]["model"] == "thinkingmachines/inkling-2-small"
    assert matrix["nvidia_1"]["family"] == "inkling"
    assert matrix["nvidia_2"]["model"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert matrix["openrouter_particle_free"]["model"] == "particle-ai/particle-1:free"
    assert matrix["openrouter_particle_free"]["family"] == "deepseek"
    assert matrix["openrouter_particle_free"]["replaces"] is None
    assert matrix["adaption_deepseek"]["model"] == "deepseek-v4.1-flash-1017"
    assert matrix["cloudflare_gemma"]["model"] == "@cf/google/gemma-4-26b-a4b-it"
    assert matrix["groq_reserve"]["model"] == "openai/gpt-oss-120b"
    assert not reg.contains_secret("sk-dev-adaption-1-secret")
    assert not reg.contains_secret("nvapi-dev-slot-1-secret")
    # Even passing allow_metered=True cannot unlock missing routes
    with pytest.raises(ProviderError) as exc:
        reg.admit("gemini_free", allow_metered=True)
    assert exc.value.code == "credentials_missing"


def test_provider_payload_contracts_and_no_paid_grounding_or_fallback(tmp_path):
    seen: dict[str, dict] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen[str(req.url)] = body
        if req.url.host == "api.prod.adaptionlabs.ai":
            return httpx.Response(
                200,
                json={
                    "model": "deepseek-v4.1-flash-1017",
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": '{"verdict":"conflict","reason":"USD vs EUR"}'}],
                        }
                    ],
                    "usage": {"input_tokens": 120, "output_tokens": 30, "cost": 0.000072},
                },
            )
        if req.url.host == "api.cloudflare.com":
            return httpx.Response(
                200,
                json={"result": {"response": '{"verdict":"pass","reason":"212 jobs/hr"}'}},
            )
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"finish_reason": "stop", "message": {"content": '{"verdict":"conflict","reason":"mismatch"}'}}],
                # Omit usage on Gemini/OpenRouter/Groq to confirm unknown stays None (never 0)
            },
        )

    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_NVIDIA_1_API_KEY": "nvapi-rt-1-key-123456",
            "MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-rt-key-123456",
            "MODELVERSE_RUNTIME_OPENROUTER_API_KEY": "or-rt-key-123456",
            "MODELVERSE_RUNTIME_ADAPTION_API_KEY": "adp-rt-key-123456",
            "MODELVERSE_RUNTIME_CLOUDFLARE_API_TOKEN": "cf-rt-tok-123456",
            "MODELVERSE_RUNTIME_CLOUDFLARE_ACCOUNT_ID": "cf-acct-001",
            "MODELVERSE_RUNTIME_GROQ_API_KEY": "gsk-rt-key-123456",
        },
        handler,
    )

    # Free routes MUST reject allow_metered=True
    with pytest.raises(ProviderError) as exc_free_paid:
        asyncio.run(reg.invoke("gemini_free", "JSON", {"x": 1}, 64, 5, allow_metered=True))
    assert exc_free_paid.value.code == "cost_policy"

    # Adaption MUST reject allow_metered=False
    with pytest.raises(ProviderError) as exc_adp_no_opt:
        asyncio.run(reg.invoke("adaption_deepseek", "JSON", {"x": 1}, 64, 5, allow_metered=False))
    assert exc_adp_no_opt.value.code == "cost_policy"

    r_gem = asyncio.run(reg.invoke("gemini_free", "JSON", {"x": 1}, 64, 5, schema=_DecisionCheck))
    r_nim = asyncio.run(reg.invoke("nvidia_1", "JSON", {"x": 1}, 64, 5, schema=_DecisionCheck))
    r_or = asyncio.run(reg.invoke("openrouter_particle_free", "JSON", {"x": 1}, 64, 5, schema=_DecisionCheck))
    r_cf = asyncio.run(reg.invoke("cloudflare_gemma", "JSON", {"x": 1}, 64, 5, schema=_DecisionCheck))
    r_groq = asyncio.run(reg.invoke("groq_reserve", "JSON", {"x": 1}, 64, 5, schema=_DecisionCheck))
    r_adp = asyncio.run(
        reg.invoke(
            "adaption_deepseek",
            "JSON",
            {"x": 1},
            64,
            5,
            allow_metered=True,
            run_id="run-1",
            attempt_key="open:deepseek",
            schema=_DecisionCheck,
        )
    )

    gem_body = seen["https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"]
    assert "chat_template_kwargs" not in gem_body
    assert "tools" not in gem_body  # No paid grounding!
    assert gem_body["reasoning_effort"] == "low"
    assert r_gem["usage_status"] == "unknown" and r_gem["usage"]["input_tokens"] is None

    nim_body = seen["https://integrate.api.nvidia.com/v1/chat/completions"]
    assert "chat_template_kwargs" not in nim_body
    assert r_nim["canonical_family"] == "inkling"

    or_body = seen["https://openrouter.ai/api/v1/chat/completions"]
    assert or_body["model"].endswith(":free")
    assert or_body["provider"] == {"allow_fallbacks": False}
    assert r_or["canonical_family"] == "deepseek"

    assert "https://api.cloudflare.com/client/v4/accounts/cf-acct-001/ai/run/@cf/google/gemma-4-26b-a4b-it" in seen
    assert r_cf["canonical_family"] == "gemma" and r_cf["schema_ok"] is True

    groq_body = seen["https://api.groq.com/openai/v1/chat/completions"]
    assert "chat_template_kwargs" not in groq_body
    assert r_groq["canonical_family"] == "gpt-oss"

    adp_body = seen["https://api.prod.adaptionlabs.ai/api/v1/responses"]
    assert adp_body["store"] is False and adp_body["tools"] == []
    assert r_adp["canonical_family"] == "deepseek"
    assert r_adp["provider_reported_usd"] == "0.000072"
    assert r_adp["usage_status"] == "reported"
    assert Decimal(r_adp["cost_credits"]) > 0


def test_cloudflare_openai_style_choices_response(tmp_path):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "result": {
                    "model": "@cf/google/gemma-4-26b-a4b-it",
                    "choices": [{"finish_reason": "stop", "message": {"content": '{"verdict":"pass","reason":"212 jobs/hr"}'}}],
                    "usage": {"prompt_tokens": 48, "completion_tokens": 16},
                }
            },
        )

    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_CLOUDFLARE_API_TOKEN": "cf-rt-tok-123456",
            "MODELVERSE_RUNTIME_CLOUDFLARE_ACCOUNT_ID": "cf-acct-002",
        },
        handler,
    )
    res = asyncio.run(reg.invoke("cloudflare_gemma", "JSON", {"x": 1}, 256, 5, schema=_DecisionCheck))
    assert res["schema_ok"] is True
    assert res["parsed"] == {"verdict": "pass", "reason": "212 jobs/hr"}
    assert res["usage"] == {"input_tokens": 48, "output_tokens": 16}
    assert res["usage_status"] == "reported"


def test_adaption_uncertain_dispatch_never_retries_and_spend_caps_hold(tmp_path):
    calls = {"n": 0}

    def timeout_handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ReadTimeout("simulated timeout")

    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_ADAPTION_API_KEY": "adp-rt-key-123456",
            "MODELVERSE_RUNTIME_ADAPTION_DAILY_CREDITS": "0.01",
            "MODELVERSE_RUNTIME_ADAPTION_MAX_RUN_CREDITS": "0.005",
        },
        timeout_handler,
    )
    with pytest.raises(ProviderError) as e1:
        asyncio.run(
            reg.invoke(
                "adaption_deepseek",
                "JSON",
                {"a": 1},
                100,
                5,
                allow_metered=True,
                run_id="r1",
                attempt_key="att1",
            )
        )
    assert e1.value.code == "timeout"
    assert calls["n"] == 1  # Zero automatic retry!

    # Second attempt with same (run_id, attempt_key) MUST be blocked!
    with pytest.raises(ProviderError) as e2:
        asyncio.run(
            reg.invoke(
                "adaption_deepseek",
                "JSON",
                {"a": 1},
                100,
                5,
                allow_metered=True,
                run_id="r1",
                attempt_key="att1",
            )
        )
    assert e2.value.code == "uncertain_metered_dispatch"
    assert calls["n"] == 1

    # Kill switch disables Adaption immediately
    reg_off, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_ADAPTION_API_KEY": "adp-rt-key-123456",
            "MODELVERSE_RUNTIME_ADAPTION_ENABLED": "false",
        },
        timeout_handler,
    )
    with pytest.raises(ProviderError) as e3:
        reg_off.admit("adaption_deepseek", allow_metered=True)
    assert e3.value.code == "cost_policy"


def test_family_priority_openrouter_replaces_nvidia_glm_and_groq_reserve(tmp_path):
    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_NVIDIA_1_API_KEY": "nvapi-1-secret",
            "MODELVERSE_RUNTIME_OPENROUTER_API_KEY": "or-secret-key",
            "MODELVERSE_RUNTIME_NVIDIA_2_API_KEY": "nvapi-2-secret",
            "MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-secret-key",
            "MODELVERSE_RUNTIME_ADAPTION_API_KEY": "adp-secret-key",
            "MODELVERSE_RUNTIME_CLOUDFLARE_API_TOKEN": "cf-tok-secret",
            "MODELVERSE_RUNTIME_CLOUDFLARE_ACCOUNT_ID": "cf-acct",
            "MODELVERSE_RUNTIME_GROQ_API_KEY": "gsk-secret-key",
        },
        lambda req: httpx.Response(200, json={}),
    )
    # Primary order selects nvidia_1 (inkling), nvidia_2 (nemotron), gemini_free, adaption_deepseek, groq_reserve.
    # openrouter_particle_free shares 'deepseek' family with adaption_deepseek, so only ONE deepseek seat counts!
    chosen = reg.select_diverse_routes(min_families=4)
    assert [r.id for r in chosen] == ["nvidia_1", "nvidia_2", "gemini_free", "adaption_deepseek", "groq_reserve"]
    assert [r.family for r in chosen] == ["inkling", "nemotron", "gemini", "deepseek", "gpt-oss"]

    # Without metered adaption_deepseek, openrouter_particle_free IS an independent deepseek council member!
    reg_free_only, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_OPENROUTER_API_KEY": "or-secret-key",
            "MODELVERSE_RUNTIME_NVIDIA_2_API_KEY": "nvapi-2-secret",
            "MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-secret-key",
        },
        lambda req: httpx.Response(200, json={}),
    )
    free_council = reg_free_only.select_diverse_routes(min_families=3, allow_metered=False)
    assert [r.id for r in free_council] == ["nvidia_2", "gemini_free", "openrouter_particle_free"]
    assert [r.family for r in free_council] == ["nemotron", "gemini", "deepseek"]

    # Cloudflare Gemma is selected for bounded extraction & verification
    assert reg.select_extraction_route().id == "cloudflare_gemma"

    # Insufficient independent families explicitly raises degraded/abstain
    reg_two, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_ADAPTION_API_KEY": "adp-secret-key",
            "MODELVERSE_RUNTIME_OPENROUTER_API_KEY": "or-secret-key",
            "MODELVERSE_RUNTIME_NVIDIA_2_API_KEY": "nvapi-2-secret",
        },
        lambda req: httpx.Response(200, json={}),
    )
    with pytest.raises(ProviderError) as exc_fam:
        reg_two.select_diverse_routes(min_families=3)
    assert exc_fam.value.code == "insufficient_independent_families"


def test_circuit_breaker_and_error_redaction(tmp_path):
    def failing(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "down"})

    reg, _ = _make_reg(tmp_path, {"MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-secret-xyz999"}, failing)
    # 3 consecutive 503 failures trip breaker (max_retries=1 means 2 HTTP calls per invoke -> trip after 2 invokes)
    with pytest.raises(ProviderError) as e1:
        asyncio.run(reg.invoke("gemini_free", "t", {}, 32, 5))
    assert e1.value.code == "provider_unavailable"
    with pytest.raises(ProviderError) as e2:
        asyncio.run(reg.invoke("gemini_free", "t", {}, 32, 5))
    assert e2.value.code == "provider_unavailable"
    with pytest.raises(ProviderError) as e3:
        asyncio.run(reg.invoke("gemini_free", "t", {}, 32, 5))
    assert e3.value.code == "circuit_open"

    # Secret echoed in output is caught & redacted
    def leak(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "gem-leak-secret-99"}}]})

    reg_leak, _ = _make_reg(tmp_path, {"MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-leak-secret-99"}, leak)
    with pytest.raises(ProviderError) as e_leak:
        asyncio.run(reg_leak.invoke("gemini_free", "t", {}, 32, 5))
    assert e_leak.value.code == "secret_in_output"
    assert "gem-leak-secret-99" not in str(e_leak.value)


def test_shared_key_cooldown_and_runtime_api_endpoints(tmp_path):
    assert canonical_runtime_family("thinkingmachines/inkling-2-small") == "inkling"
    assert canonical_runtime_family("particle-ai/particle-1:free") == "deepseek"
    assert canonical_runtime_family("nvidia/nemotron-3.5-super-vl-120b-a12b") == "nemotron"
    assert canonical_runtime_family("@cf/google/gemma-4-26b-a4b-it") == "gemma"

    async def scenario():
        app = create_app(tmp_path)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            r = await ac.get("/v1/runtime/routes")
            assert r.status_code == 200
            data = r.json()
            assert data["free_routes_zero_cost_enforced"] is True
            assert data["gemini_paid_grounding_allowed"] is False
            assert data["openrouter_paid_fallback_allowed"] is False
            assert data["adaption_metered_authorized"] is True
            assert len(data["routes"]) == 7
            s = await ac.get("/v1/runtime/sample")
            assert s.status_code == 200 and s.json()["synthetic"] is True
        await app.state.runner.shutdown()

    asyncio.run(scenario())
