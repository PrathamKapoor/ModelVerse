"""RC5.3 Free Runtime Registry & Adapter tests (SIMULATED via injected httpx.MockTransport — zero live calls!)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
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


def _make_reg(tmp_path: Path, env: dict[str, str], handler):
    store = Store(tmp_path)
    qs = RuntimeQuotaStore(store)
    return FreeRuntimeRegistry(ROOT, env_override=env, transport=httpx.MockTransport(handler), quota_store=qs), qs


def test_plane_isolation_ignores_dev_keys_and_blocks_metered_flag(tmp_path):
    # Legacy dev keys MUST NEVER populate free runtime routes!
    reg, _ = _make_reg(
        tmp_path,
        {
            "ADAPTION_1_API_KEY": "sk-dev-adaption-secret-123456",
            "NIM_1_API_KEY": "nvapi-dev-slot-secret-123456",
            "MODELVERSE_ENABLE_METERED": "true",
        },
        lambda req: httpx.Response(200, json={}),
    )
    matrix = {r["id"]: r for r in reg.status_matrix()}
    assert matrix["gemini_helium"]["status"] == "missing"
    assert matrix["nim_super"]["status"] == "missing"
    assert matrix["openrouter_free"]["status"] == "disabled"
    assert matrix["cloudflare_free"]["status"] == "disabled"
    # Even passing allow_metered=True cannot unlock disabled/missing routes!
    with pytest.raises(ProviderError) as exc:
        reg.admit("gemini_helium", allow_metered=True)
    assert exc.value.code == "credentials_missing"


def test_provider_payloads_strip_chat_template_kwargs_from_gemini_and_groq(tmp_path):
    seen_bodies: dict[str, dict] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen_bodies[req.url.host] = body
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"finish_reason": "stop", "message": {"content": '{"status":"ok"}'}}],
                # Intentionally omit usage to verify unknown usage stays None (never 0!)
            },
        )

    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-test-key-123456",
            "MODELVERSE_RUNTIME_GROQ_API_KEY": "gsk-test-key-123456",
            "MODELVERSE_RUNTIME_NVIDIA_API_KEY": "nvapi-rt-key-123456",
        },
        handler,
    )
    with pytest.raises(ProviderError) as exc_paid:
        asyncio.run(reg.invoke("gemini_helium", "Return JSON", {"x": 1}, 64, 5, allow_unknown_cost=True))
    assert exc_paid.value.code == "cost_policy"

    r_gem = asyncio.run(reg.invoke("gemini_helium", "Return JSON", {"x": 1}, 64, 5))
    r_groq = asyncio.run(reg.invoke("groq_gptoss", "Return JSON", {"x": 1}, 64, 5))
    r_nim = asyncio.run(reg.invoke("nim_ultra", "Return JSON", {"x": 1}, 64, 5))

    assert "chat_template_kwargs" not in seen_bodies["generativelanguage.googleapis.com"]
    assert "chat_template_kwargs" not in seen_bodies["api.groq.com"]
    assert "chat_template_kwargs" in seen_bodies["integrate.api.nvidia.com"]
    assert r_gem["usage"] == {"input_tokens": None, "output_tokens": None}
    assert r_gem["usage_status"] == "unknown"
    assert r_groq["canonical_family"] == "gpt-oss"
    assert r_nim["canonical_family"] == "nemotron"


@pytest.mark.parametrize(
    "status_code,body,expected_code",
    [
        (401, {"error": "bad key"}, "auth_error"),
        (403, {"error": "forbidden"}, "auth_error"),
        (429, {"error": "slow down"}, "rate_limit"),
        (503, {"error": "down"}, "provider_unavailable"),
        (200, {"choices": [{"finish_reason": "length", "message": {"content": "trunc"}}]}, "incomplete"),
        (200, {"choices": [{"finish_reason": "stop", "message": {"content": "   "}}]}, "invalid_response"),
        (200, {"choices": [{"finish_reason": "stop", "message": {"content": "leak gem-secret-xyz999"}}]}, "secret_in_output"),
    ],
)
def test_error_mapping_and_secret_redaction(tmp_path, status_code, body, expected_code):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=body, headers={"Retry-After": "12"})

    reg, _ = _make_reg(tmp_path, {"MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-secret-xyz999"}, handler)
    with pytest.raises(ProviderError) as exc:
        asyncio.run(reg.invoke("gemini_helium", "test", {}, 64, 5))
    assert exc.value.code == expected_code
    assert "gem-secret-xyz999" not in str(exc.value)


def test_shared_key_cooldown_and_family_deduplication(tmp_path):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate"}, headers={"Retry-After": "30"})

    reg, _ = _make_reg(
        tmp_path,
        {
            "MODELVERSE_RUNTIME_NVIDIA_API_KEY": "nvapi-shared-rt-key-123",
            "MODELVERSE_RUNTIME_GEMINI_API_KEY": "gem-rt-key-123456",
            "MODELVERSE_RUNTIME_GROQ_API_KEY": "gsk-rt-key-123456",
        },
        handler,
    )
    # 429 on nim_super MUST trigger shared cooldown on nim_ultra (same runtime key!)
    with pytest.raises(ProviderError) as e1:
        asyncio.run(reg.invoke("nim_super", "x", {}, 32, 5))
    assert e1.value.code == "rate_limit"
    with pytest.raises(ProviderError) as e2:
        asyncio.run(reg.invoke("nim_ultra", "x", {}, 32, 5))
    assert e2.value.code == "rate_limit"

    # Family deduplication: two Nemotron models collapse to ONE family ('nemotron')
    assert canonical_runtime_family("nvidia/nemotron-3.5-super-vl-120b-a12b") == "nemotron"
    assert canonical_runtime_family("nvidia/nemotron-3-ultra-550b-a55b") == "nemotron"
    with pytest.raises(ProviderError) as e_fam:
        reg.select_diverse_routes(["nim_super", "nim_ultra", "groq_gptoss"], min_families=3)
    assert e_fam.value.code == "insufficient_independent_families"
    diverse = reg.select_diverse_routes(["gemini_helium", "nim_super", "nim_ultra", "groq_gptoss"], min_families=3)
    assert [r.family for r in diverse] == ["gemini", "nemotron", "gpt-oss"]


def test_runtime_api_endpoints_redacted(tmp_path):
    async def scenario():
        app = create_app(tmp_path)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as ac:
            r = await ac.get("/v1/runtime/routes")
            assert r.status_code == 200
            data = r.json()
            assert data["profile"] == "free_runtime"
            assert data["zero_cost_enforced"] is True
            assert data["allow_paid_fallback"] is False
            assert len(data["routes"]) >= 5
            s = await ac.get("/v1/runtime/sample")
            assert s.status_code == 200 and s.json()["synthetic"] is True
        await app.state.runner.shutdown()

    asyncio.run(scenario())
