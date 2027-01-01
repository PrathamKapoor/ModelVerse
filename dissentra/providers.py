"""Pinned model routes with independent credentials and redacted receipts."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import time
import tomllib
from urllib.parse import urlsplit

import httpx


NIM = "https://integrate.api.nvidia.com/v1/chat/completions"
ADAPTION = "https://api.prod.adaptionlabs.ai/api/v1/responses"
RATES = {
    "glm-5.2": (Decimal("1.40"), Decimal("4.40")),
    "deepseek-v4.1-flash-1017": (Decimal("0.30"), Decimal("1.20")),
}


class ProviderError(Exception):
    def __init__(self, code, message, retry_after=None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after

    def to_dict(self):
        return {"code": self.code, "message": str(self), "retry_after": self.retry_after}


@dataclass(frozen=True)
class Route:
    id: str
    provider: str
    model: str
    url: str
    credential: str | None
    cost_status: str
    account_ref: str | None = None


def read_env(path):
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            values[key.strip()] = value.strip()
    return values


def retry_delay(value):
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return None


class Providers:
    def __init__(self, root: Path):
        launcher_env = read_env(root.parent / ".env") if (root.parent / "irys.py").is_file() else {}
        self.settings = {**launcher_env, **read_env(root / ".env"), **os.environ}
        for suffix in ("ENABLE_METERED", "ADAPTION_SHARED", "OMNI_MODEL", "OMNI_URL", "OMNI_KEY", "OMNI_FREE_NVIDIA"):
            current = "MODELVERSE_" + suffix
            if current in self.settings:
                self.settings["DISSENTRA_" + suffix] = self.settings[current]
        self.routes = {}
        self.health = {}
        for slot, model in tomllib.loads((root / "models.toml").read_text())["models"].items():
            if not model or not slot.startswith(("nim_", "adaption_")):
                continue
            provider = "nvidia" if slot.startswith("nim_") else "adaption"
            shared = "NVIDIA_API_KEY" if provider == "nvidia" else "ADAPTION_API_KEY"
            key = self.settings.get(slot.upper() + "_API_KEY")
            account_ref = slot if provider == "adaption" and key else None
            if not key and (provider == "nvidia" or self.enabled("DISSENTRA_ADAPTION_SHARED")):
                key = self.settings.get(shared)
                if provider == "adaption" and key:
                    account_ref = "adaption_shared"
            self.routes[slot] = Route(slot, provider, model, NIM if provider == "nvidia" else ADAPTION,
                                      key, "free" if provider == "nvidia" else "metered", account_ref)
        model = self.settings.get("DISSENTRA_OMNI_MODEL")
        if model:
            url = self.settings.get("DISSENTRA_OMNI_URL") or "http://localhost:20128/v1"
            parts = urlsplit(url)
            if parts.scheme in ("http", "https") and parts.hostname in ("localhost", "127.0.0.1", "::1") and not parts.username and not parts.query and not parts.fragment:
                key = self.settings.get("DISSENTRA_OMNI_KEY")
                direct_models = {item.model for item in self.routes.values() if item.provider == "nvidia"}
                isolated_free = bool(key and model.startswith("nvidia/") and model.removeprefix("nvidia/") in direct_models
                                     and self.enabled("DISSENTRA_OMNI_FREE_NVIDIA"))
                self.routes["omniroute"] = Route("omniroute", "omniroute", model, url.rstrip("/") + "/chat/completions",
                                                  key, "free" if isolated_free else "unknown")

    def enabled(self, flag):
        return self.settings.get(flag, "").lower() in {"1", "true", "yes"}

    def list(self):
        return [self.public(route) for route in self.routes.values()]

    def public(self, route):
        status = "configured" if route.credential or route.provider == "omniroute" else "credentials_missing"
        if route.cost_status != "free" and not self.enabled("DISSENTRA_ENABLE_METERED"):
            status = "cost_policy"
        return {"id": route.id, "provider": route.provider, "model": route.model,
                "status": self.health.get(route.id, {}).get("status", status),
                "cost_status": route.cost_status, "account_ref": route.account_ref, **self.health.get(route.id, {})}

    def admit(self, slot, allow_metered):
        route = self.routes.get(slot)
        if not route:
            raise ProviderError("route_unknown", "The selected route is not configured.")
        if not route.credential and route.provider != "omniroute":
            raise ProviderError("credentials_missing", "The selected route needs a configured key.")
        if route.cost_status != "free" and (not self.enabled("DISSENTRA_ENABLE_METERED") or not allow_metered):
            raise ProviderError("cost_policy", "This route requires explicit metered-use authorization.")
        if route.cost_status == "unknown":
            raise ProviderError("cost_unknown", "This gateway route has no provable spend ceiling.")
        if route.cost_status == "metered" and route.model not in RATES:
            raise ProviderError("cost_unknown", "Pricing for this model has not been configured.")
        return route

    @staticmethod
    def estimated_cost(route, input_tokens, output_tokens):
        if route.cost_status == "free":
            return Decimal(0)
        input_rate, output_rate = RATES[route.model]
        return (input_rate * input_tokens + output_rate * output_tokens) / 1_000_000

    def contains_secret(self, text):
        secrets = [value for key, value in self.settings.items()
                   if key.endswith("_API_KEY") or key in {"DISSENTRA_OMNI_KEY", "MODELVERSE_OMNI_KEY"}]
        return any(len(value) >= 8 and value in text for value in secrets)

    async def invoke(self, slot, instruction, payload, max_tokens, timeout, *, allow_unknown_cost=False):
        route = self.admit(slot, allow_unknown_cost)
        user_input = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        if self.contains_secret(user_input):
            raise ProviderError("secret_in_input", "Remove configured credentials from supplied data.")
        headers = {"Authorization": "Bearer " + route.credential} if route.credential else {}
        if route.provider == "adaption":
            body = {"model": route.model, "instructions": instruction, "input": user_input,
                    "max_output_tokens": max_tokens, "store": False, "tools": []}
        else:
            body = {"model": route.model, "messages": [{"role": "system", "content": instruction},
                    {"role": "user", "content": user_input}], "max_tokens": max_tokens, "stream": False}
            if route.model.removeprefix("nvidia/").startswith(("nemotron-3-ultra", "nemotron-3.5-super")) or route.id in {"nim_2", "nim_3"}:
                body["chat_template_kwargs"] = {"enable_thinking": False}
                body["response_format"] = {"type": "json_object"}
        start = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False) as client:
                response = await client.post(route.url, headers=headers, json=body)
            if response.status_code == 429:
                raise ProviderError("rate_limit", "Provider request limit reached.", retry_delay(response.headers.get("Retry-After")))
            if response.status_code in (401, 403):
                raise ProviderError("credential_rejected", "Provider rejected access to this model.")
            if response.status_code >= 500:
                raise ProviderError("provider_unavailable", "Provider returned a server error.")
            if response.status_code != 200:
                raise ProviderError("request_rejected", f"Provider rejected the request (HTTP {response.status_code}).")
            data = response.json()
            if route.provider == "omniroute" and route.cost_status == "free":
                reported = data.get("model")
                if reported not in {route.model, route.model.removeprefix("nvidia/")}:
                    raise ProviderError("identity_mismatch", "The gateway did not return the pinned NVIDIA model.")
            usage = data.get("usage") or {}
            if route.provider == "adaption":
                output = "".join(part["text"] for item in data.get("output", [])
                                 if item.get("type") == "message" for part in item.get("content", [])
                                 if part.get("type") == "output_text")
                counts = (usage.get("input_tokens"), usage.get("output_tokens"))
                finish = data.get("status")
            else:
                choice = data["choices"][0]
                output = choice["message"].get("content")
                counts = (usage.get("prompt_tokens"), usage.get("completion_tokens"))
                finish = choice.get("finish_reason")
            usage = {label: value if type(value) is int and value >= 0 else None
                     for label, value in zip(("input_tokens", "output_tokens"), counts)}
            if isinstance(output, str) and self.contains_secret(output):
                raise ProviderError("secret_in_output", "The provider response contained a configured credential.")
        except (httpx.TimeoutException, TimeoutError):
            raise ProviderError("timeout", "Provider call timed out. Usage may be unknown.") from None
        except httpx.RequestError:
            raise ProviderError("network_error", "Provider network request failed.") from None
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            raise ProviderError("invalid_response", "Provider returned an invalid response.") from None
        elapsed = round((time.monotonic() - start) * 1000)
        result = {"requested_model": route.model, "effective_model": data.get("model"),
                  "effective_provider": route.provider if route.provider != "omniroute" else None,
                  "provider": route.provider, "cost_status": route.cost_status, "latency_ms": elapsed,
                  "usage": usage, "finish": finish, "output_text": output}
        reported_cost = (data.get("usage") or {}).get("cost") if route.provider == "adaption" else None
        quoted = Decimal(str(reported_cost)) if type(reported_cost) in (int, float) else None
        result["provider_reported_usd"] = str(quoted) if quoted is not None and quoted.is_finite() and quoted >= 0 else None
        if all(value is not None for value in usage.values()):
            result.update(cost_credits=str(self.estimated_cost(route, *usage.values())),
                          cost_basis="developer_tier" if route.cost_status == "free" else "tariff_estimate")
        else:
            result.update(cost_credits=None, cost_basis="unknown")
        self.health[slot] = {"status": "live", "latency_ms": elapsed, "effective_model": data.get("model")}
        return result
