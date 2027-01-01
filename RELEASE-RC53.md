# ModelVerse 1.0 RC5.3 — Live Deployed Advisory Demo, Runtime Pool & Correctness Closure

**Branch:** `modelverse-rc5.3` (descended from `modelverse-rc5.2` @ `fd47707834ef30ee723077cffd6da8bb1123c932`)  
**Staged / Promoted Deployment:** `dpl_4YFpHWQBvjKBE5W6XvofnL1XM8dC` (`https://modelverse-rc51-e9guac8gf-hex-sembly.vercel.app`) inside existing project **`hex-sembly/modelverse-rc51`** (zero new Vercel projects created).  
**Rollback Target (RC5.2):** `dpl_AoPmD6Ttvng3XGdNyeM2e44iqweX` (`https://modelverse-rc51-kjqq6n1fc-hex-sembly.vercel.app`).

## 1. Environment & Plane Isolation
- **All 8 dedicated `MODELVERSE_RUNTIME_*` secrets + 3 Adaption runtime spend controls** imported securely via authenticated Vercel CLI (`--sensitive`, `Hidden / Secret`) into `hex-sembly/modelverse-rc51` for both `Production` and `Preview`. Zero development keys uploaded, zero secret values printed or committed.
- **Note on `ADAPTION_1_API_KEY`:** Per owner instruction (2027-01-01), `ADAPTION_1_API_KEY` is retired from development worker usage and reassigned solely to runtime `adaption_deepseek`.
- **OpenRouter catalog fix:** Replaced absent dated alias `z-ai/glm-5.3-20260816:free` with live `$0/$0` verified endpoint **`z-ai/glm-5.3:free`** (`provider.allow_fallbacks: false`).
- **Gemini free-tier lock:** Free-tier only (`tools` omitted / no paid grounding, `reasoning_effort: "low"`).

## 2. Live Qualification Matrix (Real Tasks — Never "Hello World")
Evidence files: [`evidence/rc53-deployed-council.json`](evidence/rc53-deployed-council.json), [`evidence/rc53-deployed-extraction.json`](evidence/rc53-deployed-extraction.json), [`evidence/rc53-runtime-qualification.json`](evidence/rc53-runtime-qualification.json).

| Route ID | Model ID | Family | Role | Deployed Vercel Result | Local Qualification Result |
|---|---|---|---|---|---|
| `nvidia_2` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nemotron` | Primary council | **QUALIFIED** (`1158.1 ms`, `165/98` tok, `cost=0`, `verdict: unknown`, cited `S1, S2`) | **QUALIFIED** (`2407.0 ms`, `172/84` tok, `verdict: conflict`) |
| `groq_reserve` | `openai/gpt-oss-120b` | `gpt-oss` | Reserve | **QUALIFIED** (`856.7 ms`, `236/381` tok, `cost=0`, `verdict: conflict`, cited `['S1', 'S2']`) | `invalid_schema` prior to fence/list coercion |
| `cloudflare_gemma` | `@cf/google/gemma-4-26b-a4b-it` | `gemma` | Extraction & verification | **QUALIFIED** (`3242.3 ms`, `105/431` tok, `cost=0`, `value: 212`, exact verbatim quote) | Fixed parser (`result.choices[0].message.content`) |
| `adaption_deepseek` | `deepseek-v4.1-flash-1017` | `deepseek` | Primary council (metered) | `incomplete` (truncated in 22s serverless cap) | **QUALIFIED** (`2218.0 ms`, `178/253` tok, `provider_reported_usd: $0.000714`, `verdict: conflict`) |
| `gemini_free` | `gemini-helium` | `gemini` | Primary council (free) | `timeout` (intermittent latency spike > 22s) | Catalog `HTTP 200`; direct probe `HTTP 200` (`57` out tok, `verdict: conflict`) |
| `openrouter_glm_free` | `z-ai/glm-5.3:free` | `glm` | Replacement for `nvidia_1` | `rate_limit` (`HTTP 429`, upstream shared pool) | Catalog verified `$0/$0`, `HTTP 429` upstream |
| `nvidia_1` | `z-ai/glm-5.3-flash` | `glm` | Primary council (free) | `timeout` (NVIDIA hosted queue stalled) | Catalog verified `HTTP 200`, `ReadTimeout` |

### Deployed Advisory Demo Behavior
- **Deterministic engine (`dissentra.quorum`):** **`blocked`** (`eligible: []`) on both `procurement-usd-eur` and `procurement-threshold-reopen`.
- **Live council summary (`procurement-usd-eur`):** `2/3` distinct healthy families responded (`nemotron`, `gpt-oss`) → honestly returned **`quorum_met: false`**, `"Only 2/3 distinct healthy families responded; advisory only."`
- **Honest labeling:** Always returns `LIVE_ADVISORY_NO_CUSTODY`, `verified_approval: false`, `irys_custody: "unavailable_public_serverless"`, `quota_store: "ephemeral_not_durable_on_serverless"`.
- **Security negative controls (verified live on Vercel):**
  - Unknown scenario → `HTTP 400`
  - Arbitrary `prompt` field → `HTTP 400`
  - Cross-origin `POST` (`Origin: https://evil.example.com`) → `HTTP 403`

## 3. Truthful Readiness Matrix (P0 Hardened — `rc5.3.2`)
- **Public metered Adaption dispatch:** **HARD-DISABLED** (`HTTP 403` on `include_metered` or `adaption_deepseek`).
- **Duplicate routes:** **REJECTED** (`HTTP 400`).
- **Public rate limiting:** Best-effort per-instance sliding window (`6/min` per IP, `30/min` per instance → `HTTP 429` + `Retry-After`). Explicitly reports `durable_quota_store: false` — no durable global spending limits claimed on serverless.
- **No public `adaption_limits` advertised** on `GET /api/live-demo`.

| Surface | Status | Notes |
|---|---|---|
| Public recorded replay (`https://modelverse.prathkap.in/`) | **LIVE** | Hero, Blender clips, 6-station Factory, Evidence Graph, Threshold Ruler, Replay, and dark Irys Archive preserved verbatim |
| Protected public live advisory endpoint (`/api/live-demo`) | **LIVE (free routes only, advisory)** | Curated scenarios only, real Python `dissentra.quorum` + free `runtime_providers`, metered Adaption disabled, zero secrets exposed, **no durable quota/approval/Irys custody** |
| Local full loopback workbench (`python -m modelverse`) | **QUALIFIED** | Full Compare / Review / Reopen + atomic SQLite outbox + live Blackboard 1.1.0 MCP custody |
| Public multi-user full approval (`G7`) | **HOLD** | Requires durable public DB/queue/auth/custody |
## 4. Final RC5.3.3 Model Selection
- **`nvidia_1`:** `thinkingmachines/inkling-2-small` (`family: inkling`, primary independent council member, `max_tokens=2048`)
- **`nvidia_2`:** `nvidia/nemotron-3.5-super-vl-120b-a12b` (`family: nemotron`, primary independent council member)
- **`openrouter_particle_free`:** `particle-ai/particle-1:free` (`family: deepseek` via underlying lineage, independent public council member — **NOT** a Nemotron replacement, `$0/$0` verified, `allow_fallbacks: false`)
- **`gemini_free`**, **`groq_reserve`**, **`cloudflare_gemma`**: unchanged
- **`adaption_deepseek`**: disabled on public endpoint (`HTTP 403`)
- **CSP:** `connect-src 'self'` preserved on hosted `docs/index.html`
