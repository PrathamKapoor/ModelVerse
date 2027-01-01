# ModelVerse RC5.3 — Runtime Provider Setup & Qualification

## 1. Plane Isolation (Non-Negotiable)
Product runtime inference (`runtime-models.toml` + `dissentra/runtime_providers.py`) reads **exclusively** `MODELVERSE_RUNTIME_*` environment variables.

The following development credentials are **never** loaded, resolved, logged, or serialized by the product runtime plane:
- `ADAPTION_1_API_KEY`, `ADAPTION_2_API_KEY`, `ADAPTION_API_KEY`
- `NVIDIA_API_KEY`, `NIM_1_API_KEY`, `NIM_2_API_KEY`, `NIM_3_API_KEY`, `NIM_4_API_KEY`

## 2. Configured Product Runtime Pool
| Route ID | Provider | Model ID | Family | Role | Pricing Policy | Credential Env |
|---|---|---|---|---|---|---|
| `nvidia_1` | NVIDIA NIM | `z-ai/glm-5.3-flash` | `glm` | Primary council | Free tier (hard zero-cost) | `MODELVERSE_RUNTIME_NVIDIA_1_API_KEY` |
| `nvidia_2` | NVIDIA NIM | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nemotron` | Primary council | Free tier (hard zero-cost) | `MODELVERSE_RUNTIME_NVIDIA_2_API_KEY` |
| `gemini_free` | Google AI Studio | `gemini-helium` *(fallbacks: `gemini-3.8-flash`, `gemini-3.5-flash-lite`)* | `gemini` | Primary council | **Free tier only; no paid grounding** | `MODELVERSE_RUNTIME_GEMINI_API_KEY` |
| `adaption_deepseek` | Adaption | `deepseek-v4.1-flash-1017` | `deepseek` | Primary council | **Metered authorized** (separate caps) | `MODELVERSE_RUNTIME_ADAPTION_API_KEY` |
| `openrouter_glm_free` | OpenRouter | `z-ai/glm-5.3:free` *(replaces retired `z-ai/glm-5.3-20260816:free`)* | `glm` | Replacement for `nvidia_1` *(not extra vote)* | **`:free` only ($0/$0 verified); `allow_fallbacks: false`** | `MODELVERSE_RUNTIME_OPENROUTER_API_KEY` |
| `cloudflare_gemma` | Cloudflare Workers AI | `@cf/google/gemma-4-26b-a4b-it` | `gemma` | Bounded extraction & verification | Free allocation (hard zero-cost) | `MODELVERSE_RUNTIME_CLOUDFLARE_API_TOKEN` + `MODELVERSE_RUNTIME_CLOUDFLARE_ACCOUNT_ID` |
| `groq_reserve` | Groq | `openai/gpt-oss-120b` | `gpt-oss` | Low-priority reserve | Free tier (hard zero-cost) | `MODELVERSE_RUNTIME_GROQ_API_KEY` |

### Important Catalog Notes (Verify Live Once Keys Are Set)
- **Gemini free tier:** Free-tier inputs may be used by Google to improve products (except under EEA/UK terms). Do **not** send confidential documents over free tiers without explicit consent. Never enable paid billing or grounding (`tools` omitted).
- **OpenRouter dated snapshot:** `z-ai/glm-5.3-20260816:free` is pinned exactly as specified. OpenRouter rotates dated free snapshots (e.g., toward `z-ai/glm-5.3:free`); verify `$0.00` prompt/completion pricing via `/api/v1/models` with your key before relying on it. `provider.allow_fallbacks: false` blocks silent fallback to paid variants.
- **Adaption metered spend controls (gitignored `.env`):**
  - `MODELVERSE_RUNTIME_ADAPTION_ENABLED=true` (set `false` as instant kill switch)
  - `MODELVERSE_RUNTIME_ADAPTION_DAILY_CREDITS=0.10`
  - `MODELVERSE_RUNTIME_ADAPTION_MAX_RUN_CREDITS=0.05`
  - Uncertain metered dispatches (`timeout`, `network_error`, `5xx`) are **never** retried automatically.

## 3. Dependencies
No new third-party dependencies are required. The runtime provider layer uses only Python stdlib (`tomllib`, `sqlite3`, `decimal`, `hashlib`, `urllib.parse`, `dataclasses`) plus existing pinned `httpx==0.29.0` and `pydantic==2.14.4`.

## 4. Populating Credentials & Running Real Qualification
1. Edit your gitignored repo-root `.env` (`C:\Pratham\Irys\Dissentra\.env`) and paste your dedicated `MODELVERSE_RUNTIME_*` keys. Never commit `.env` or paste keys into frontend/browser code.
2. Run the redacted task-based qualification harness (never "Hello World"):
   ```powershell
   .\.venv\Scripts\python.exe scripts\qualify_runtime_providers.py
   # Include authorized metered Adaption DeepSeek qualification:
   .\.venv\Scripts\python.exe scripts\qualify_runtime_providers.py --allow-metered
   ```
3. Inspect `evidence/rc53-runtime-qualification.json` for exact latency, effective model ID, schema compliance, semantic accuracy, token usage (`null` when unreported), cost credits, and provider-reported USD.
4. Inspect live runtime status inside the local workspace at `http://127.0.0.1:8765/#/connections` (or `GET /v1/runtime/routes`).
