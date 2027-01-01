"""RC5.3 Product Runtime Provider Registry, Routing, Quota & Spend Enforcement.

Strictly isolates the PRODUCT RUNTIME plane from the DEVELOPMENT worker plane:
- Loads ONLY credentials in the MODELVERSE_RUNTIME_* namespace.
  Never reads ADAPTION_1_API_KEY, ADAPTION_2_API_KEY, ADAPTION_API_KEY, NVIDIA_API_KEY,
  or NIM_1..4_API_KEY.
- Free routes (nvidia_1, nvidia_2, gemini_free, openrouter_glm_free, cloudflare_gemma,
  groq_reserve) enforce HARD ZERO-COST policy regardless of caller flags:
  - Gemini: free-tier only, never enables paid grounding (tools omitted / disabled).
  - OpenRouter: explicit ':free' suffix required, provider.allow_fallbacks=false.
- Adaption (adaption_deepseek, deepseek-v4.1-flash-1017) is explicitly authorized as a
  metered runtime provider using its dedicated MODELVERSE_RUNTIME_ADAPTION_API_KEY,
  separate daily/per-run spend caps (MODELVERSE_RUNTIME_ADAPTION_*), kill switch,
  durable SQLite spend ledger, and ZERO automatic retries on uncertain dispatches.
- Pinned allowlisted HTTPS base URLs only; zero HTTP redirects.
- Per-route circuit breaker, account-wide durable RPM/daily quota, bounded retries for
  provably unbilled free-route transient errors, structured JSON/Pydantic validation,
  conservative canonical model-family deduplication, and full secret redaction.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import tomllib
from typing import Any
from urllib.parse import urlsplit

import httpx

from .providers import ProviderError, read_env, retry_delay


ALLOWLISTED_HOSTS = frozenset({
    "generativelanguage.googleapis.com",
    "integrate.api.nvidia.com",
    "api.groq.com",
    "openrouter.ai",
    "api.cloudflare.com",
    "api.prod.adaptionlabs.ai",
})

FORBIDDEN_RUNTIME_PROVIDERS = frozenset({"cerebras"})

FORBIDDEN_DEV_KEYS = frozenset({
    "ADAPTION_1_API_KEY",
    "ADAPTION_2_API_KEY",
    "ADAPTION_API_KEY",
    "NVIDIA_API_KEY",
    "NIM_1_API_KEY",
    "NIM_2_API_KEY",
    "NIM_3_API_KEY",
    "NIM_4_API_KEY",
})

COUNCIL_FAMILY_ORDER = ("glm", "nemotron", "gemini", "deepseek")


def canonical_runtime_family(model_id: str | None, declared_family: str | None = None) -> str:
    """Conservative cross-provider family identity so variants never count as separate votes."""
    raw = (model_id or "").lower()
    if "nemotron" in raw:
        return "nemotron"
    if "gemini" in raw:
        return "gemini"
    if "gemma" in raw:
        return "gemma"
    if "gpt-oss" in raw:
        return "gpt-oss"
    if "qwen" in raw:
        return "qwen"
    if "llama" in raw:
        return "llama"
    if "deepseek" in raw or "particle" in raw:
        return "deepseek"
    if "inkling" in raw:
        return "inkling"
    if "glm" in raw:
        return "glm"
    if declared_family:
        return declared_family.strip().lower()
    return "unknown"


def _dec(value: Any, default: str) -> Decimal:
    try:
        out = Decimal(str(value if value not in (None, "") else default))
    except (InvalidOperation, ValueError, TypeError):
        raise ProviderError("cost_policy", "Configured runtime spend limit is invalid.") from None
    if not out.is_finite() or out < 0:
        raise ProviderError("cost_policy", "Configured runtime spend limit must be finite and non-negative.")
    return out


@dataclass(frozen=True)
class RuntimeRoute:
    id: str
    provider: str
    model: str
    family: str
    role: str
    priority: int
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
    max_retries: int = 1
    timeout_s: float = 45.0
    replaces: str | None = None
    allow_paid_grounding: bool = False
    allow_provider_fallback: bool = False
    account_id: str | None = None
    rate_per_mtok_input: Decimal = Decimal("0")
    rate_per_mtok_output: Decimal = Decimal("0")
    free_tier_fallbacks: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_metered(self) -> bool:
        return self.pricing_tier == "metered_authorized"

    @property
    def account_key_fingerprint(self) -> str:
        """Stable redacted identifier for sharing RPM/daily quota across models sharing one API key."""
        if not self.credential:
            return f"{self.provider}:missing"
        return f"{self.provider}:{sha256(self.credential.encode('utf-8')).hexdigest()[:12]}"


class RuntimeQuotaStore:
    """Durable SQLite account-wide RPM/day quota AND separate metered runtime spend ledger."""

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
            db.execute("""
                CREATE TABLE IF NOT EXISTS modelverse_runtime_spend (
                    reservation_id TEXT PRIMARY KEY,
                    utc_day TEXT NOT NULL,
                    route_id TEXT NOT NULL,
                    run_id TEXT,
                    attempt_key TEXT,
                    amount TEXT NOT NULL,
                    state TEXT NOT NULL,
                    provider_reported_usd TEXT,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS mv_rt_spend_day
                ON modelverse_runtime_spend(utc_day, route_id, state)
            """)

    def check_and_reserve(self, route: RuntimeRoute, now_ts: float | None = None) -> int:
        now_ts = time.time() if now_ts is None else now_ts
        day = datetime.fromtimestamp(now_ts, timezone.utc).date().isoformat()
        acct = route.account_key_fingerprint
        with self.store.connection(write=True) as db:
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

    # --- Separate metered runtime spend accounting (Adaption DeepSeek) ---

    def has_uncertain_attempt(self, run_id: str | None, attempt_key: str | None) -> bool:
        if not run_id or not attempt_key:
            return False
        with self.store.connection() as db:
            row = db.execute(
                "SELECT 1 FROM modelverse_runtime_spend WHERE run_id=? AND attempt_key=? "
                "AND state IN ('dispatched', 'uncertain') LIMIT 1",
                (run_id, attempt_key),
            ).fetchone()
        return row is not None

    def reserve_spend(
        self,
        reservation_id: str,
        route: RuntimeRoute,
        amount: Decimal,
        *,
        daily_cap: Decimal,
        max_run_cap: Decimal,
        run_id: str | None = None,
        attempt_key: str | None = None,
    ) -> None:
        if self.has_uncertain_attempt(run_id, attempt_key):
            raise ProviderError(
                "uncertain_metered_dispatch",
                "Previous metered runtime dispatch outcome is uncertain; automatic retry is blocked.",
            )
        day = datetime.now(timezone.utc).date().isoformat()
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            day_rows = db.execute(
                "SELECT amount FROM modelverse_runtime_spend WHERE utc_day=? AND route_id=? AND state != 'failed_known'",
                (day, route.id),
            ).fetchall()
            day_spent = sum((Decimal(r[0]) for r in day_rows), Decimal("0"))
            if day_spent + amount > daily_cap:
                raise ProviderError("runtime_daily_credit_cap", "Authorized runtime daily spend ceiling has been reached.")
            if run_id:
                run_rows = db.execute(
                    "SELECT amount FROM modelverse_runtime_spend WHERE run_id=? AND route_id=? AND state != 'failed_known'",
                    (run_id, route.id),
                ).fetchall()
                run_spent = sum((Decimal(r[0]) for r in run_rows), Decimal("0"))
                if run_spent + amount > max_run_cap:
                    raise ProviderError("runtime_run_credit_cap", "Authorized runtime per-run spend ceiling has been reached.")
            db.execute(
                "INSERT INTO modelverse_runtime_spend(reservation_id, utc_day, route_id, run_id, attempt_key, amount, state, provider_reported_usd, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (reservation_id, day, route.id, run_id, attempt_key, str(amount), "reserved", None, stamp),
            )

    def mark_spend(
        self,
        reservation_id: str,
        state: str,
        *,
        actual_amount: Decimal | None = None,
        provider_reported_usd: str | None = None,
    ) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            if state == "failed_known":
                db.execute(
                    "UPDATE modelverse_runtime_spend SET state='failed_known', amount='0', updated_at=? WHERE reservation_id=?",
                    (stamp, reservation_id),
                )
            elif actual_amount is not None:
                db.execute(
                    "UPDATE modelverse_runtime_spend SET state=?, amount=?, provider_reported_usd=COALESCE(?, provider_reported_usd), updated_at=? "
                    "WHERE reservation_id=?",
                    (state, str(actual_amount), provider_reported_usd, stamp, reservation_id),
                )
            else:
                db.execute(
                    "UPDATE modelverse_runtime_spend SET state=?, provider_reported_usd=COALESCE(?, provider_reported_usd), updated_at=? "
                    "WHERE reservation_id=?",
                    (state, provider_reported_usd, stamp, reservation_id),
                )

    def spend_summary_today(self, route_id: str = "adaption_deepseek") -> dict:
        day = datetime.now(timezone.utc).date().isoformat()
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT amount, state, provider_reported_usd FROM modelverse_runtime_spend WHERE utc_day=? AND route_id=?",
                (day, route_id),
            ).fetchall()
        totals: dict[str, Decimal] = {
            "settled": Decimal("0"),
            "reserved": Decimal("0"),
            "dispatched": Decimal("0"),
            "uncertain": Decimal("0"),
            "failed_known": Decimal("0"),
        }
        reported_total = Decimal("0")
        reported_count = 0
        for amt, state, rep in rows:
            totals[state if state in totals else "uncertain"] += Decimal(amt)
            if rep is not None:
                reported_total += Decimal(rep)
                reported_count += 1
        committed = totals["settled"] + totals["reserved"] + totals["dispatched"] + totals["uncertain"]
        return {
            "utc_day": day,
            "committed_credits": str(committed),
            "settled_credits": str(totals["settled"]),
            "uncertain_credits": str(totals["uncertain"]),
            "provider_reported_usd": str(reported_total) if reported_count else None,
            "records": len(rows),
        }


def _validate_base_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWLISTED_HOSTS:
        raise ProviderError("invalid_endpoint", "Runtime route URL is not on the pinned HTTPS allowlist.")
    return url


class _CircuitBreaker:
    """Per-route circuit breaker that opens after consecutive transient/timeout/5xx failures."""

    def __init__(self, threshold: int = 3, cooldown_s: float = 60.0):
        self.threshold = max(1, threshold)
        self.cooldown_s = max(1.0, cooldown_s)
        self._failures: dict[str, int] = {}
        self._open_until: dict[str, float] = {}

    def check(self, route_id: str, now_ts: float | None = None) -> None:
        now_ts = time.monotonic() if now_ts is None else now_ts
        until = self._open_until.get(route_id, 0.0)
        if until > now_ts:
            raise ProviderError(
                "circuit_open",
                f"Circuit breaker open for runtime route '{route_id}'.",
                retry_after=round(until - now_ts, 1),
            )

    def record_success(self, route_id: str) -> None:
        self._failures.pop(route_id, None)
        self._open_until.pop(route_id, None)

    def record_failure(self, route_id: str, now_ts: float | None = None) -> None:
        now_ts = time.monotonic() if now_ts is None else now_ts
        count = self._failures.get(route_id, 0) + 1
        self._failures[route_id] = count
        if count >= self.threshold:
            self._open_until[route_id] = now_ts + self.cooldown_s

    def state(self, route_id: str, now_ts: float | None = None) -> dict:
        now_ts = time.monotonic() if now_ts is None else now_ts
        until = self._open_until.get(route_id, 0.0)
        is_open = until > now_ts
        return {
            "state": "open" if is_open else "closed",
            "consecutive_failures": self._failures.get(route_id, 0),
            "cooldown_seconds": round(max(0.0, until - now_ts), 1) if is_open else 0.0,
        }


class FreeRuntimeRegistry:
    """Isolated RC5.3 product runtime registry (free routes + separately capped Adaption DeepSeek)."""

    def __init__(
        self,
        root: Path,
        *,
        env_override: dict[str, str] | None = None,
        transport=None,
        quota_store: RuntimeQuotaStore | None = None,
    ):
        self.root = Path(root)
        self.transport = transport
        self.quota_store = quota_store
        # STRICT PLANE ISOLATION: keep ONLY MODELVERSE_RUNTIME_* keys; drop all dev keys!
        if env_override is not None:
            raw_env = {
                k: v for k, v in env_override.items()
                if k.startswith("MODELVERSE_RUNTIME_") and k not in FORBIDDEN_DEV_KEYS
            }
        else:
            launcher = read_env(self.root.parent / ".env") if (self.root.parent / "irys.py").is_file() else {}
            merged = {**launcher, **read_env(self.root / ".env"), **os.environ}
            raw_env = {
                k: v for k, v in merged.items()
                if k.startswith("MODELVERSE_RUNTIME_") and k not in FORBIDDEN_DEV_KEYS
            }
        self.runtime_env = raw_env
        self.health: dict[str, dict] = {}
        self.routes: dict[str, RuntimeRoute] = {}
        self.profile = "runtime_mixed_free_plus_authorized_adaption"
        cb_failures = 3
        cb_cooldown = 60.0

        cfg_path = self.root / "runtime-models.toml"
        if cfg_path.is_file():
            raw = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
            self.profile = str(raw.get("profile", self.profile))
            cb_failures = int(raw.get("circuit_breaker_failures", 3))
            cb_cooldown = float(raw.get("circuit_breaker_cooldown_s", 60.0))
            for route_id, spec in (raw.get("routes") or {}).items():
                provider = str(spec.get("provider", "")).lower()
                if provider in FORBIDDEN_RUNTIME_PROVIDERS:
                    continue
                model = str(spec.get("model", "")).strip()
                base_url = str(spec.get("base_url", "")).strip()
                cred_env = str(spec.get("credential_env", "")).strip()
                if not cred_env.startswith("MODELVERSE_RUNTIME_") or cred_env in FORBIDDEN_DEV_KEYS:
                    continue
                credential = (self.runtime_env.get(cred_env) or "").strip() or None
                acct_env = str(spec.get("account_id_env", "")).strip()
                acct_id = (self.runtime_env.get(acct_env) or "").strip() or None if acct_env else None
                self.routes[route_id] = RuntimeRoute(
                    id=route_id,
                    provider=provider,
                    model=model,
                    family=canonical_runtime_family(model, spec.get("family")),
                    role=str(spec.get("role", "council_primary")),
                    priority=int(spec.get("priority", 50)),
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
                    max_retries=int(spec.get("max_retries", 0 if provider == "adaption" else 1)),
                    timeout_s=float(spec.get("timeout_s", 45.0)),
                    replaces=spec.get("replaces"),
                    allow_paid_grounding=bool(spec.get("allow_paid_grounding", False)),
                    allow_provider_fallback=bool(spec.get("allow_provider_fallback", False)),
                    account_id=acct_id,
                    rate_per_mtok_input=_dec(spec.get("rate_per_mtok_input"), "0"),
                    rate_per_mtok_output=_dec(spec.get("rate_per_mtok_output"), "0"),
                    free_tier_fallbacks=tuple(spec.get("free_tier_fallbacks") or ()),
                )
        self.breaker = _CircuitBreaker(threshold=cb_failures, cooldown_s=cb_cooldown)

    def adaption_limits(self) -> dict:
        enabled_raw = (self.runtime_env.get("MODELVERSE_RUNTIME_ADAPTION_ENABLED") or "true").strip().lower()
        enabled = enabled_raw in {"1", "true", "yes"}
        daily = _dec(self.runtime_env.get("MODELVERSE_RUNTIME_ADAPTION_DAILY_CREDITS"), "0.10")
        max_run = _dec(self.runtime_env.get("MODELVERSE_RUNTIME_ADAPTION_MAX_RUN_CREDITS"), "0.05")
        spent = self.quota_store.spend_summary_today("adaption_deepseek") if self.quota_store else None
        return {
            "enabled": enabled,
            "daily_credits": str(daily),
            "max_run_credits": str(max_run),
            "spent_today": spent,
        }

    def admit(self, route_id: str, allow_metered: bool = False) -> RuntimeRoute:
        """Enforce hard zero-cost on free routes and separate spend/auth gates on Adaption."""
        route = self.routes.get(route_id)
        if route is None:
            raise ProviderError("route_unknown", "Runtime route is not in the product runtime catalog.")
        if route.provider in FORBIDDEN_RUNTIME_PROVIDERS:
            raise ProviderError("cost_policy", "This provider is excluded from the product runtime pool.")
        if not route.enabled:
            raise ProviderError("route_disabled", "Runtime route is disabled until entitlement is confirmed.")
        if route.provider == "openrouter":
            if not route.model.endswith(":free"):
                raise ProviderError("cost_policy", "OpenRouter runtime routes must explicitly use ':free' model IDs.")
            if route.allow_provider_fallback:
                raise ProviderError("cost_policy", "OpenRouter paid provider fallback is forbidden.")
        if route.provider == "gemini" and route.allow_paid_grounding:
            raise ProviderError("cost_policy", "Gemini paid grounding is strictly forbidden.")
        if route.pricing_tier == "paid":
            raise ProviderError("cost_policy", "Unauthorized paid routes are strictly forbidden.")
        if not route.credential:
            raise ProviderError("credentials_missing", f"Set {route.credential_env} to enable this runtime route.")
        if route.provider == "cloudflare" and not route.account_id:
            raise ProviderError(
                "credentials_missing",
                "Set MODELVERSE_RUNTIME_CLOUDFLARE_ACCOUNT_ID to enable the Cloudflare Gemma route.",
            )
        _validate_base_url(route.base_url)

        if route.is_metered:
            limits = self.adaption_limits()
            if not limits["enabled"]:
                raise ProviderError("cost_policy", "Metered Adaption runtime route is disabled by MODELVERSE_RUNTIME_ADAPTION_ENABLED.")
            if not allow_metered:
                raise ProviderError("cost_policy", "Authorized metered Adaption route requires explicit allow_metered=True.")
            if route.rate_per_mtok_input <= 0 and route.rate_per_mtok_output <= 0:
                raise ProviderError("cost_unknown", "Metered runtime route is missing tariff rates.")
        else:
            # Free routes NEVER accept allow_metered=True — hard zero-cost lock!
            if allow_metered:
                raise ProviderError("cost_policy", "Paid or metered fallback is forbidden on free runtime routes.")
        self.breaker.check(route.id)
        return route

    def status_matrix(self) -> list[dict]:
        rows = []
        adaption_lim = self.adaption_limits()
        for route in sorted(self.routes.values(), key=lambda r: (r.priority, r.id)):
            cb = self.breaker.state(route.id)
            if not route.enabled:
                state = "disabled"
            elif route.is_metered and not adaption_lim["enabled"]:
                state = "disabled_by_kill_switch"
            elif not route.credential or (route.provider == "cloudflare" and not route.account_id):
                state = "missing"
            elif cb["state"] == "open":
                state = "circuit_open"
            elif route.is_metered:
                state = self.health.get(route.id, {}).get("status", "metered_authorized_pending_auth")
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
                "role": route.role,
                "replaces": route.replaces,
                "priority": route.priority,
                "credential_env": route.credential_env,
                "status": state,
                "pricing_tier": route.pricing_tier,
                "zero_cost_only": not route.is_metered,
                "circuit_breaker": cb,
                "capabilities": {
                    "json_mode": route.supports_json_mode,
                    "vision": route.supports_vision,
                    "chat_template_kwargs": route.supports_chat_template_kwargs,
                    "allow_paid_grounding": route.allow_paid_grounding,
                    "allow_provider_fallback": route.allow_provider_fallback,
                    "max_context_tokens": route.max_context_tokens,
                },
                "account_ref": route.account_key_fingerprint if route.credential else None,
                "quota": quota,
                "spend_today": adaption_lim["spent_today"] if route.is_metered else None,
            })
        return rows

    def contains_secret(self, text: str) -> bool:
        return any(val and len(val) >= 8 and val in text for val in self.runtime_env.values())

    def select_diverse_routes(
        self,
        route_ids: list[str] | None = None,
        *,
        min_families: int = 3,
        allow_metered: bool = True,
    ) -> list[RuntimeRoute]:
        """Select healthy routes with distinct model families.

        Default council ordering prioritizes:
          glm (nvidia_1, falling back to openrouter_glm_free as replacement — never both!),
          nemotron (nvidia_2), gemini (gemini_free), deepseek (adaption_deepseek),
          and finally groq_reserve (gpt-oss) as low-priority reserve.
        """
        candidates = (
            route_ids
            if route_ids is not None
            else [
                r.id
                for r in sorted(self.routes.values(), key=lambda x: (x.priority, x.id))
                if r.role in {"council_primary", "council_replacement", "reserve"}
            ]
        )
        chosen: list[RuntimeRoute] = []
        seen_families: set[str] = set()
        for rid in candidates:
            route = self.routes.get(rid)
            if route is None:
                continue
            if route.family in seen_families:
                continue
            try:
                admitted = self.admit(rid, allow_metered=(allow_metered and route.is_metered))
            except ProviderError:
                continue
            chosen.append(admitted)
            seen_families.add(admitted.family)
        if len(chosen) < min_families:
            raise ProviderError(
                "insufficient_independent_families",
                f"Need {min_families} distinct runtime families; found {len(chosen)} ({sorted(seen_families)}). Degraded/abstain.",
            )
        return chosen

    def select_extraction_route(self) -> RuntimeRoute:
        """Select Cloudflare Gemma for bounded evidence extraction & verification tasks."""
        preferred = [
            r.id for r in sorted(self.routes.values(), key=lambda x: (x.priority, x.id))
            if r.role == "extraction_verification"
        ]
        for rid in preferred:
            try:
                return self.admit(rid, allow_metered=False)
            except ProviderError:
                continue
        raise ProviderError("extraction_route_unavailable", "No bounded extraction/verification route is currently available.")

    def _estimate_worst_case_cost(self, route: RuntimeRoute, instruction: str, payload: dict, max_tokens: int) -> Decimal:
        if not route.is_metered:
            return Decimal("0")
        approx_in_tokens = max(64, (len(instruction) + len(json.dumps(payload, ensure_ascii=False))) // 3)
        return (
            route.rate_per_mtok_input * Decimal(approx_in_tokens)
            + route.rate_per_mtok_output * Decimal(max_tokens)
        ) / Decimal("1000000")

    def _build_payload(self, route: RuntimeRoute, instruction: str, payload: dict, max_tokens: int) -> tuple[str, dict, dict]:
        headers = {
            "Authorization": f"Bearer {route.credential}",
            "Content-Type": "application/json",
        }
        url = _validate_base_url(route.base_url)
        user_text = json.dumps(payload, ensure_ascii=False)
        if route.provider == "adaption":
            body = {
                "model": route.model,
                "instructions": instruction,
                "input": user_text,
                "max_output_tokens": max_tokens,
                "store": False,
                "tools": [],
            }
            return url, headers, body

        if route.provider == "cloudflare":
            if not route.account_id:
                raise ProviderError("credentials_missing", "Cloudflare runtime route requires account ID.")
            url = f"{url}/accounts/{route.account_id}/ai/run/{route.model}"
            body = {
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": user_text},
                ],
                "max_tokens": max_tokens,
            }
            return url, headers, body

        body: dict[str, Any] = {
            "model": route.model,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": user_text},
            ],
            "max_tokens": max_tokens,
            "stream": False,
        }
        if route.supports_json_mode:
            body["response_format"] = {"type": "json_object"}
        # CRITICAL: pass NIM-specific chat_template_kwargs ONLY to routes declaring support!
        if route.supports_chat_template_kwargs:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        if route.provider == "gemini":
            # Explicitly forbid paid grounding/search tools on Gemini free tier.
            body.pop("tools", None)
            # Keep reasoning budget compact so structured JSON completes cleanly.
            body["reasoning_effort"] = "low"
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
        timeout: float | None = None,
        *,
        allow_unknown_cost: bool = False,
        allow_metered: bool = False,
        run_id: str | None = None,
        attempt_key: str | None = None,
        require_json: bool = False,
        schema: Any = None,
    ) -> dict:
        route = self.admit(route_id, allow_metered=(allow_metered or allow_unknown_cost))
        eff_timeout = route.timeout_s if timeout is None else timeout
        max_attempts = 1 + (0 if route.is_metered else max(0, route.max_retries))
        last_err: ProviderError | None = None

        for attempt_idx in range(max_attempts):
            res_id = self.quota_store.check_and_reserve(route) if self.quota_store else None
            spend_res_id: str | None = None
            if route.is_metered and self.quota_store:
                limits = self.adaption_limits()
                est = self._estimate_worst_case_cost(route, instruction, payload, max_tokens)
                spend_res_id = f"rt:{route.id}:{run_id or 'adhoc'}:{attempt_key or sha256(str(time.time_ns()).encode()).hexdigest()[:12]}"
                self.quota_store.reserve_spend(
                    spend_res_id,
                    route,
                    est,
                    daily_cap=Decimal(limits["daily_credits"]),
                    max_run_cap=Decimal(limits["max_run_credits"]),
                    run_id=run_id,
                    attempt_key=attempt_key,
                )
            url, headers, body = self._build_payload(route, instruction, payload, max_tokens)
            t0 = time.monotonic()
            if spend_res_id and self.quota_store:
                self.quota_store.mark_spend(spend_res_id, "dispatched")
            try:
                async with httpx.AsyncClient(
                    timeout=eff_timeout, trust_env=False, follow_redirects=False, transport=self.transport
                ) as client:
                    resp = await client.post(url, headers=headers, json=body)
            except httpx.TimeoutException:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "timeout")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain")
                self.breaker.record_failure(route.id)
                raise ProviderError("timeout", "Runtime provider timed out. Billing outcome may be uncertain.") from None
            except httpx.RequestError:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "network_error")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain")
                self.breaker.record_failure(route.id)
                raise ProviderError("network_error", "Runtime network request failed.") from None

            latency_ms = round((time.monotonic() - t0) * 1000, 1)
            if resp.status_code in {401, 403}:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "auth_error")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "failed_known")
                raise ProviderError("auth_error", f"Runtime credential rejected (HTTP {resp.status_code}).")
            if resp.status_code == 429:
                delay = retry_delay(resp.headers.get("retry-after")) or 30.0
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "rate_limited", retry_after_s=delay)
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "failed_known")
                raise ProviderError("rate_limit", "Runtime provider rate limit reached.", retry_after=delay)
            if resp.status_code >= 500:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "provider_unavailable")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain")
                self.breaker.record_failure(route.id)
                last_err = ProviderError("provider_unavailable", f"Runtime provider unavailable (HTTP {resp.status_code}).")
                if attempt_idx + 1 < max_attempts and not route.is_metered:
                    continue
                raise last_err
            if resp.status_code >= 400:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "bad_request")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "failed_known")
                raise ProviderError("bad_request", f"Runtime provider returned HTTP {resp.status_code}.")

            try:
                data = resp.json()
            except ValueError:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "invalid_response")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain")
                raise ProviderError("invalid_response", "Runtime provider returned invalid JSON.") from None

            if route.provider == "adaption":
                output_text = "".join(
                    part["text"]
                    for item in (data.get("output") or [])
                    if isinstance(item, dict) and item.get("type") == "message"
                    for part in (item.get("content") or [])
                    if isinstance(part, dict) and part.get("type") == "output_text"
                )
                finish = data.get("status")
                eff_model = data.get("model") or route.model
                usage_raw = data.get("usage") if isinstance(data.get("usage"), dict) else {}
                in_tok = usage_raw.get("input_tokens") if isinstance(usage_raw.get("input_tokens"), int) else None
                out_tok = usage_raw.get("output_tokens") if isinstance(usage_raw.get("output_tokens"), int) else None
                quoted = usage_raw.get("cost")
                rep_dec = Decimal(str(quoted)) if type(quoted) in (int, float) else None
                provider_reported_usd = str(rep_dec) if rep_dec is not None and rep_dec.is_finite() and rep_dec >= 0 else None
            elif route.provider == "cloudflare":
                result_obj = data.get("result") or {}
                choices = result_obj.get("choices") or []
                if choices and isinstance(choices[0], dict):
                    choice = choices[0]
                    output_text = (choice.get("message") or {}).get("content")
                    finish = choice.get("finish_reason") or ("stop" if output_text else "empty")
                    eff_model = result_obj.get("model") or route.model
                else:
                    output_text = result_obj.get("response")
                    finish = "stop" if output_text else "empty"
                    eff_model = route.model
                usage_raw = result_obj.get("usage") if isinstance(result_obj.get("usage"), dict) else {}
                in_tok = usage_raw.get("prompt_tokens") if isinstance(usage_raw.get("prompt_tokens"), int) else None
                out_tok = usage_raw.get("completion_tokens") if isinstance(usage_raw.get("completion_tokens"), int) else None
                provider_reported_usd = None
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
                in_tok = usage_raw.get("prompt_tokens") if isinstance(usage_raw.get("prompt_tokens"), int) else None
                out_tok = usage_raw.get("completion_tokens") if isinstance(usage_raw.get("completion_tokens"), int) else None
                provider_reported_usd = None

            if finish in {"length", "content_filter", "incomplete"}:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "incomplete")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain", provider_reported_usd=provider_reported_usd)
                raise ProviderError("incomplete", f"Runtime output truncated ({finish}).")
            if not isinstance(output_text, str) or not output_text.strip():
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "empty_output")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain", provider_reported_usd=provider_reported_usd)
                raise ProviderError("invalid_response", "Runtime provider returned empty content.")
            if route.credential and route.credential in output_text:
                if res_id is not None and self.quota_store:
                    self.quota_store.mark(res_id, "secret_in_output")
                if spend_res_id and self.quota_store:
                    self.quota_store.mark_spend(spend_res_id, "uncertain", provider_reported_usd=provider_reported_usd)
                raise ProviderError("secret_in_output", "Provider output contained credential material and was redacted.")

            parsed = None
            schema_ok = True
            if require_json or schema is not None:
                try:
                    raw_json = output_text.strip()
                    if raw_json.startswith("```"):
                        lines = raw_json.splitlines()
                        if lines and lines[0].startswith("```"):
                            lines = lines[1:]
                        if lines and lines[-1].strip() == "```":
                            lines = lines[:-1]
                        raw_json = "\n".join(lines).strip()
                    parsed = json.loads(raw_json)
                    if schema is not None:
                        parsed = schema.model_validate(parsed).model_dump()
                except Exception:
                    schema_ok = False
                    if res_id is not None and self.quota_store:
                        self.quota_store.mark(res_id, "schema_error")
                    if spend_res_id and self.quota_store:
                        actual = None
                        if in_tok is not None and out_tok is not None:
                            actual = (route.rate_per_mtok_input * in_tok + route.rate_per_mtok_output * out_tok) / Decimal("1000000")
                        self.quota_store.mark_spend(
                            spend_res_id,
                            "settled" if actual is not None else "uncertain",
                            actual_amount=actual,
                            provider_reported_usd=provider_reported_usd,
                        )
                    raise ProviderError("invalid_schema", "Runtime provider output failed JSON/schema validation.") from None

            actual_cost: Decimal | None
            if not route.is_metered:
                actual_cost = Decimal("0")
            elif in_tok is not None and out_tok is not None:
                actual_cost = (route.rate_per_mtok_input * in_tok + route.rate_per_mtok_output * out_tok) / Decimal("1000000")
            else:
                actual_cost = None

            if spend_res_id and self.quota_store:
                self.quota_store.mark_spend(
                    spend_res_id,
                    "settled" if actual_cost is not None else "uncertain",
                    actual_amount=actual_cost,
                    provider_reported_usd=provider_reported_usd,
                )
            if res_id is not None and self.quota_store:
                self.quota_store.mark(res_id, "succeeded")
            self.breaker.record_success(route.id)
            self.health[route.id] = {
                "status": "live",
                "latency_ms": latency_ms,
                "effective_model": eff_model,
            }
            return {
                "route_id": route.id,
                "role": route.role,
                "output_text": output_text,
                "parsed": parsed,
                "schema_ok": schema_ok,
                "effective_model": eff_model,
                "effective_provider": route.provider,
                "canonical_family": canonical_runtime_family(eff_model, route.family),
                "finish": finish,
                "latency_ms": latency_ms,
                "usage": {"input_tokens": in_tok, "output_tokens": out_tok},
                "cost_credits": str(actual_cost) if actual_cost is not None else None,
                "provider_reported_usd": provider_reported_usd,
                "usage_status": "reported" if (in_tok is not None and out_tok is not None) else "unknown",
            }
        raise last_err or ProviderError("provider_unavailable", "Runtime provider invocation exhausted bounded retries.")
