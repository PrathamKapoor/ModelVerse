"""RC5.3 Free Runtime Provider Registry & Adapter Abstraction.

Strictly separates the PRODUCT RUNTIME resource plane from the DEVELOPMENT worker plane:
- Loads ONLY credentials in the MODELVERSE_RUNTIME_* namespace (never ADAPTION_*, never NIM_1..4_API_KEY!).
- Hard zero-cost enforcement: refuses paid/metered/unconfirmed-paid routes regardless of caller flags.
- Pinned allowlisted HTTPS base URLs only; zero HTTP redirects.
- Provider-specific capability flags (never sends chat_template_kwargs to Gemini or Groq!).
- Durable SQLite account-wide quota tracking (shared across models using the same credential).
- Reports unknown token usage honestly as None (never silently 0).
- Conservative canonical model-family deduplication across providers.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import tomllib
from urllib.parse import urlsplit

import httpx

from .providers import ProviderError, read_env, retry_delay


ALLOWLISTED_HOSTS = frozenset({
    "generativelanguage.googleapis.com",
    "integrate.api.nvidia.com",
    "api.groq.com",
    "openrouter.ai",
    "api.cloudflare.com",
})

FORBIDDEN_RUNTIME_PROVIDERS = frozenset({"adaption", "cerebras"})


def canonical_runtime_family(model_id: str | None, declared_family: str | None = None) -> str:
    """Conservative cross-provider family identity so Nemotron variants never count as separate families."""
    raw = (model_id or "").lower()
    if "nemotron" in raw:
        return "nemotron"
    if "gemini" in raw:
        return "gemini"
    if "gpt-oss" in raw:
        return "gpt-oss"
    if "qwen" in raw:
        return "qwen"
    if "llama" in raw:
        return "llama"
    if "deepseek" in raw:
        return "deepseek"
    if "glm" in raw:
        return "glm"
    if declared_family:
        return declared_family.strip().lower()
    return "unknown"


@dataclass(frozen=True)
class RuntimeRoute:
    id: str
    provider: str
    model: str
    family: str
    credential_env: str
    credential: str | None
    base_url: str
    enabled: bool
    pricing_tier: str
    supports_json_mode: bool
    supports_vision: bool
    supports_chat_template_kwargs: bool
    max_context_tokens: int
    rpm_limit: int
    daily_request_limit: int
    account_id: str | None = None

    @property
    def account_key_fingerprint(self) -> str:
        """Stable redacted identifier for sharing RPM/daily quota across models sharing one API key."""
        if not self.credential:
            return f"{self.provider}:missing"
        return f"{self.provider}:{sha256(self.credential.encode('utf-8')).hexdigest()[:12]}"


class RuntimeQuotaStore:
    """Durable SQLite account-wide RPM and UTC-day request admission (survives restarts)."""

    def __init__(self, store):
        self.store = store
        with store.connection(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS modelverse_runtime_quota (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_key TEXT NOT NULL,
                    route_id TEXT NOT NULL,
                    utc_day TEXT NOT NULL,
                    ts REAL NOT NULL,
                    state TEXT NOT NULL,
                    retry_after REAL
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS mv_rt_quota_acct_day
                ON modelverse_runtime_quota(account_key, utc_day, ts)
            """)

    def check_and_reserve(self, route: RuntimeRoute, now_ts: float | None = None) -> int:
        now_ts = time.time() if now_ts is None else now_ts
        day = datetime.fromtimestamp(now_ts, timezone.utc).date().isoformat()
        acct = route.account_key_fingerprint
        with self.store.connection(write=True) as db:
            # Check active cooldown (e.g. from prior 429 Retry-After)
            cool = db.execute(
                "SELECT MAX(retry_after) FROM modelverse_runtime_quota WHERE account_key=? AND retry_after > ?",
                (acct, now_ts),
            ).fetchone()[0]
            if cool is not None and cool > now_ts:
                raise ProviderError("rate_limit", "Runtime account is in quota cooldown.", retry_after=round(cool - now_ts, 1))
            daily_count = db.execute(
                "SELECT COUNT(*) FROM modelverse_runtime_quota WHERE account_key=? AND utc_day=? AND state != 'local_reject'",
                (acct, day),
            ).fetchone()[0]
            if daily_count >= route.daily_request_limit:
                raise ProviderError("quota_exhausted", "Runtime account reached its local daily request ceiling.")
            rpm_count = db.execute(
                "SELECT COUNT(*) FROM modelverse_runtime_quota WHERE account_key=? AND ts >= ? AND state != 'local_reject'",
                (acct, now_ts - 60.0),
            ).fetchone()[0]
            if rpm_count >= route.rpm_limit:
                raise ProviderError("rate_limit", "Runtime account reached its local per-minute request ceiling.", retry_after=15.0)
            cur = db.execute(
                "INSERT INTO modelverse_runtime_quota(account_key, route_id, utc_day, ts, state, retry_after) VALUES(?,?,?,?,?,?)",
                (acct, route.id, day, now_ts, "reserved", None),
            )
            return int(cur.lastrowid)

    def mark(self, reservation_id: int, state: str, retry_after_s: float | None = None) -> None:
        cool_until = (time.time() + max(1.0, retry_after_s)) if retry_after_s else None
        with self.store.connection(write=True) as db:
            db.execute(
                "UPDATE modelverse_runtime_quota SET state=?, retry_after=COALESCE(?, retry_after) WHERE id=?",
                (state, cool_until, reservation_id),
            )

    def account_usage_today(self, route: RuntimeRoute) -> dict:
        now_ts = time.time()
        day = datetime.fromtimestamp(now_ts, timezone.utc).date().isoformat()
        acct = route.account_key_fingerprint
        with self.store.connection() as db:
            daily = db.execute(
                "SELECT COUNT(*) FROM modelverse_runtime_quota WHERE account_key=? AND utc_day=? AND state != 'local_reject'",
                (acct, day),
            ).fetchone()[0]
            rpm = db.execute(
                "SELECT COUNT(*) FROM modelverse_runtime_quota WHERE account_key=? AND ts >= ? AND state != 'local_reject'",
                (acct, now_ts - 60.0),
            ).fetchone()[0]
            cool = db.execute(
                "SELECT MAX(retry_after) FROM modelverse_runtime_quota WHERE account_key=? AND retry_after > ?",
                (acct, now_ts),
            ).fetchone()[0]
        return {
            "utc_day": day,
            "daily_used": int(daily),
            "daily_limit": route.daily_request_limit,
            "rpm_used": int(rpm),
            "rpm_limit": route.rpm_limit,
            "cooldown_seconds": round(max(0.0, cool - now_ts), 1) if cool else 0.0,
        }


def _validate_base_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWLISTED_HOSTS:
        raise ProviderError("invalid_endpoint", "Runtime route URL is not on the pinned HTTPS allowlist.")
    return url


class FreeRuntimeRegistry:
    """Isolated zero-cost runtime provider registry (never loads dev Adaption/NIM keys)."""

    def __init__(self, root: Path, *, env_override: dict[str, str] | None = None, transport=None, quota_store: RuntimeQuotaStore | None = None):
        self.root = Path(root)
        self.transport = transport
        self.quota_store = quota_store
        # STRICT PLANE ISOLATION: read ONLY MODELVERSE_RUNTIME_* keys (never ADAPTION_*, never NIM_1..4_API_KEY!)
        if env_override is not None:
            raw_env = dict(env_override)
        else:
            launcher = read_env(self.root.parent / ".env") if (self.root.parent / "irys.py").is_file() else {}
            merged = {**launcher, **read_env(self.root / ".env"), **os.environ}
            raw_env = {k: v for k, v in merged.items() if k.startswith("MODELVERSE_RUNTIME_")}
        self.runtime_env = raw_env
        self.health: dict[str, dict] = {}
        self.routes: dict[str, RuntimeRoute] = {}
        cfg_path = self.root / "runtime-models.toml"
        if cfg_path.is_file():
            raw = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
            for route_id, spec in (raw.get("routes") or {}).items():
                provider = str(spec.get("provider", "")).lower()
                if provider in FORBIDDEN_RUNTIME_PROVIDERS:
                    continue
                model = str(spec.get("model", "")).strip()
                base_url = str(spec.get("base_url", "")).strip()
                cred_env = str(spec.get("credential_env", "")).strip()
                if not cred_env.startswith("MODELVERSE_RUNTIME_"):
                    continue
                credential = (self.runtime_env.get(cred_env) or "").strip() or None
                acct_env = str(spec.get("account_id_env", "")).strip()
                acct_id = (self.runtime_env.get(acct_env) or "").strip() or None if acct_env else None
                self.routes[route_id] = RuntimeRoute(
                    id=route_id,
                    provider=provider,
                    model=model,
                    family=canonical_runtime_family(model, spec.get("family")),
                    credential_env=cred_env,
                    credential=credential,
                    base_url=base_url,
                    enabled=bool(spec.get("enabled", False)),
                    pricing_tier=str(spec.get("pricing_tier", "free_unconfirmed")),
                    supports_json_mode=bool(spec.get("supports_json_mode", False)),
                    supports_vision=bool(spec.get("supports_vision", False)),
                    supports_chat_template_kwargs=bool(spec.get("supports_chat_template_kwargs", False)),
                    max_context_tokens=int(spec.get("max_context_tokens", 32768)),
                    rpm_limit=int(spec.get("rpm_limit", 10)),
                    daily_request_limit=int(spec.get("daily_request_limit", 50)),
                    account_id=acct_id,
                )

    def admit(self, route_id: str, allow_metered: bool = False) -> RuntimeRoute:
        """Hard zero-cost runtime admission. Legacy metered flags CANNOT bypass this gate."""
        route = self.routes.get(route_id)
        if route is None:
            raise ProviderError("route_unknown", "Runtime route is not in the free runtime catalog.")
        if route.provider in FORBIDDEN_RUNTIME_PROVIDERS:
            raise ProviderError("cost_policy", "Development or metered providers are forbidden in product runtime.")
        if not route.enabled:
            raise ProviderError("route_disabled", "Runtime route is disabled until free tier eligibility is confirmed.")
        if route.provider == "openrouter" and not route.model.endswith(":free"):
            raise ProviderError("cost_policy", "OpenRouter runtime routes must explicitly use ':free' model IDs.")
        if route.pricing_tier == "paid":
            raise ProviderError("cost_policy", "Paid routes are strictly forbidden in product runtime.")
        if not route.credential:
            raise ProviderError("credentials_missing", f"Set {route.credential_env} to enable this free runtime route.")
        _validate_base_url(route.base_url)
        # Never allow caller flag to unlock paid fallback; zero-cost policy is absolute!
        if allow_metered:
            raise ProviderError("cost_policy", "Metered or paid fallback is forbidden in the free runtime profile.")
        return route

    def status_matrix(self) -> list[dict]:
        rows = []
        for route in self.routes.values():
            if not route.enabled:
                state = "disabled"
            elif not route.credential:
                state = "missing"
            elif route.pricing_tier == "free_confirmed":
                state = self.health.get(route.id, {}).get("status", "free_confirmed")
            else:
                state = self.health.get(route.id, {}).get("status", "configured_unverified")
            quota = self.quota_store.account_usage_today(route) if self.quota_store else None
            if quota and (quota["daily_used"] >= quota["daily_limit"] or quota["cooldown_seconds"] > 0):
                state = "quota_exhausted"
            rows.append({
                "id": route.id,
                "provider": route.provider,
                "model": route.model,
                "family": route.family,
                "credential_env": route.credential_env,
                "status": state,
                "pricing_tier": route.pricing_tier,
                "zero_cost_only": True,
                "capabilities": {
                    "json_mode": route.supports_json_mode,
                    "vision": route.supports_vision,
                    "chat_template_kwargs": route.supports_chat_template_kwargs,
                    "max_context_tokens": route.max_context_tokens,
                },
                "account_ref": route.account_key_fingerprint if route.credential else None,
                "quota": quota,
            })
        return rows

    def contains_secret(self, text: str) -> bool:
        return any(val and len(val) >= 8 and val in text for val in self.runtime_env.values())

    def select_diverse_routes(self, route_ids: list[str], *, min_families: int = 3) -> list[RuntimeRoute]:
        """Select healthy configured routes with distinct canonical model families."""
        chosen: list[RuntimeRoute] = []
        seen_families: set[str] = set()
        for rid in route_ids:
            try:
                route = self.admit(rid, allow_metered=False)
            except ProviderError:
                continue
            if route.family in seen_families:
                continue
            chosen.append(route)
            seen_families.add(route.family)
        if len(chosen) < min_families:
            raise ProviderError(
                "insufficient_independent_families",
                f"Need {min_families} distinct free runtime families; found {len(chosen)} ({sorted(seen_families)}).",
            )
        return chosen

    def _build_payload(self, route: RuntimeRoute, instruction: str, payload: dict, max_tokens: int) -> tuple[str, dict, dict]:
        headers = {
            "Authorization": f"Bearer {route.credential}",
            "Content-Type": "application/json",
        }
        url = _validate_base_url(route.base_url)
        if route.provider == "cloudflare":
            if not route.account_id:
                raise ProviderError("credentials_missing", "Cloudflare runtime route requires account ID.")
            url = f"{url}/accounts/{route.account_id}/ai/run/{route.model}"
            body = {
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                "max_tokens": max_tokens,
            }
            return url, headers, body

        body: dict = {
            "model": route.model,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "max_tokens": max_tokens,
            "stream": False,
        }
        if route.supports_json_mode:
            body["response_format"] = {"type": "json_object"}
        # CRITICAL: pass NIM-specific chat_template_kwargs ONLY to routes that declare support (never Gemini or Groq!)
        if route.supports_chat_template_kwargs:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        if route.provider == "openrouter":
            headers["X-Title"] = "ModelVerse"
            body["provider"] = {"allow_fallbacks": False}
        return url, headers, body

    async def invoke(
        self,
        route_id: str,
        instruction: str,
        payload: dict,
        max_tokens: int,
        timeout: float,
        *,
        allow_unknown_cost: bool = False,
    ) -> dict:
        route = self.admit(route_id, allow_metered=allow_unknown_cost)
        res_id = self.quota_store.check_and_reserve(route) if self.quota_store else None
        url, headers, body = self._build_payload(route, instruction, payload, max_tokens)
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(
                timeout=timeout, trust_env=False, follow_redirects=False, transport=self.transport
            ) as client:
                resp = await client.post(url, headers=headers, json=body)
        except httpx.TimeoutException:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "timeout")
            raise ProviderError("timeout", "Free runtime provider timed out.") from None
        except httpx.RequestError:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "network_error")
            raise ProviderError("network_error", "Free runtime network request failed.") from None

        latency_ms = round((time.monotonic() - t0) * 1000, 1)
        if resp.status_code in {401, 403}:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "auth_error")
            raise ProviderError("auth_error", f"Runtime credential rejected (HTTP {resp.status_code}).")
        if resp.status_code == 429:
            delay = retry_delay(resp.headers.get("retry-after")) or 30.0
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "rate_limited", retry_after_s=delay)
            raise ProviderError("rate_limit", "Runtime provider rate limit reached.", retry_after=delay)
        if resp.status_code >= 500:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "provider_unavailable")
            raise ProviderError("provider_unavailable", f"Runtime provider unavailable (HTTP {resp.status_code}).")
        if resp.status_code >= 400:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "bad_request")
            raise ProviderError("bad_request", f"Runtime provider returned HTTP {resp.status_code}.")

        try:
            data = resp.json()
        except ValueError:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "invalid_response")
            raise ProviderError("invalid_response", "Runtime provider returned invalid JSON.") from None

        if route.provider == "cloudflare":
            result_obj = data.get("result") or {}
            output_text = result_obj.get("response")
            eff_model = route.model
            finish = "stop" if output_text else "empty"
            usage_raw = {}
        else:
            choices = data.get("choices") or []
            if not choices or not isinstance(choices[0], dict):
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "invalid_response")
                raise ProviderError("invalid_response", "Runtime provider returned no choices.")
            choice = choices[0]
            msg = choice.get("message") or {}
            output_text = msg.get("content")
            finish = choice.get("finish_reason")
            eff_model = data.get("model") or route.model
            usage_raw = data.get("usage") if isinstance(data.get("usage"), dict) else {}

        if finish in {"length", "content_filter"}:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "incomplete")
            raise ProviderError("incomplete", f"Runtime output truncated ({finish}).")
        if not isinstance(output_text, str) or not output_text.strip():
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "empty_output")
            raise ProviderError("invalid_response", "Runtime provider returned empty content.")
        if route.credential and route.credential in output_text:
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "secret_in_output")
            raise ProviderError("secret_in_output", "Provider output contained credential material and was redacted.")

        # NEVER report missing usage as 0! Keep unknown as None.
        in_tok = usage_raw.get("prompt_tokens") if isinstance(usage_raw.get("prompt_tokens"), int) else None
        out_tok = usage_raw.get("completion_tokens") if isinstance(usage_raw.get("completion_tokens"), int) else None
        if res_id is not None and self.quota_store:
            self.quota_store.mark(res_id, "succeeded")
        return {
            "output_text": output_text,
            "effective_model": eff_model,
            "effective_provider": route.provider,
            "canonical_family": canonical_runtime_family(eff_model, route.family),
            "finish": finish,
            "latency_ms": latency_ms,
            "usage": {"input_tokens": in_tok, "output_tokens": out_tok},
            "cost_credits": "0",
            "usage_status": "reported" if (in_tok is not None and out_tok is not None) else "unknown",
        }
