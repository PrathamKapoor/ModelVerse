# Resource status

8 logical processors, 15.6 GiB RAM, Qualcomm Adreno X1-45, 548 GiB free on C. Python 3.12.10, Node 24.21.0, npm 11.19.0, Git 2.55.0, Codex 0.180.0. HTTPS to NVIDIA, Adaption, GitHub and npm responded. Launcher --check validated all slots without inference. Numbered credentials are present for every slot. Account remaining quotas and reset windows are unknown.

| Slot | Configured model | Route | Preflight | Latency | Pricing and capabilities |
|---|---|---|---|---|---|
| nim_1 | z-ai/glm-5.3-flash | NVIDIA Chat Completions | timeout | 18.22 s | developer tier, quota unknown |
| nim_2 | nvidia/nemotron-3-ultra-550b-a55b | NVIDIA Chat Completions | 200, text, effective model matched | 0.83 s | developer tier, quota unknown |
| nim_3 | nvidia/nemotron-3.5-super-vl-120b-a12b | NVIDIA Chat Completions | 200, text, effective model matched | 0.59 s | developer tier, quota unknown |
| nim_4 | thinkingmachines/inkling-2-small | NVIDIA Chat Completions | 200, text, effective model matched | 0.73 s | developer tier, quota unknown |
| adaption_1 | glm-5.2 | Adaption Responses | 200 catalog, exact model present, inference withheld | 4.41 s | 1.40 input and 4.40 output credits per million tokens before cache discount |
| adaption_2 | deepseek-v4.1-flash-1017 | Adaption Responses | 200 catalog, exact model present, inference withheld | 2.12 s | 0.30 input and 1.20 output credits per million tokens before cache discount |

Adaption publishes 25 RPM on Free and 50 on Builder. Account plans are unknown. External worker concurrency starts at 2. OmniRoute localhost:20128 did not respond. AO command unavailable in PATH. Blackboard npm 0.2.4 is published under MIT.

## Verified product adapters and worker contributions

- The clean demo completed 12/12 validated calls using nim_2 and nim_3. Three seats were isolated and a model family was repeated.
- Two NVIDIA authoring workers returned the actual candidate provider adapter, synthetic dossier and Quorum draft. Worker receipts include effective model IDs, tokens and latency. The coordinator corrected unsupported interfaces and invalid output before integration.
- Product OmniRoute 3.8.56 was tested on a separate authenticated, loopback NVIDIA-only instance. Catalog discovery, direct product adapter and a normal single mode API run all passed. The gateway reported the expected effective model. It did not independently report an effective provider field. The instance was stopped after the probe.
- Irys Blackboard 1.1.0 uses the pinned upstream six-tool bundle and genuine stdio communication. The installed legacy npm candidate was removed. Crossref live metadata discovery returned five DOI records.
- The NVIDIA developer tier had no documented account reset or remaining quota in these receipts. No paid inference was run. Adaption prices and account authorization remain separate from authenticated model discovery.
