# Third-party software and references

| Project | Tested version or reference | License and use |
|---|---|---|
| Irys stateful swarms Blackboard MCP | git 4015f9b56a351e6428232879f20391ea8e6c4ecb, upstream server 1.1.0 | MIT. Original standalone Node stdio bundle downloaded at exact Git revision and SHA-256. No upstream code modifications. |
| Python MCP SDK | 2.4.1 | MIT. Stdio client, discovery and validated tool requests. |
| FastAPI / Starlette / Uvicorn | see requirements.lock.txt | MIT / BSD-3-Clause / BSD-3-Clause. Local server and API. |
| Pydantic and httpx | see requirements.lock.txt | MIT / BSD-3-Clause. Input/output validation and provider HTTP. |
| SQLite | bundled with Python 3.12 | Public domain. App execution and artifact persistence. |
| Playwright | pinned in package-lock.json | Apache-2.0. Automated browser checks. |
| NVIDIA NIM | API v1, exact model IDs in models.toml | Hosted inference on documented developer route; no models vendored. |
| Adaption Labs | Responses API v1 | Provider adapter and live authenticated discovery only. Listed credit-priced models remain metered. |
| Crossref | public REST API v1 | Live bibliographic metadata. No full-text republishing. |
| OmniRoute | 3.8.56 | MIT. Optional OpenAI-compatible gateway. Live discovery, product adapter and one actual product run verified with a dedicated local NVIDIA route. |
| Orchestrator.inc | upstream repository review | Reference for isolated sessions. No code copied or runtime dependency. |
| Council of High Intelligence and Claude Council | upstream repository review | Prior art for independent opening and anonymous review. Dissentra implements its own protocol and interface. |
| GPT Researcher, Promptfoo, FActScore, Corroborate MCP and Claim Polygraph | relevant research infrastructure | References only, no code included. |
| MOSAIC and Hexsembly v1.0 | owner-supplied PDFs | Methodology and campaign management ideas. No upstream implementations or PDFs bundled. |

- Irys pinned source and license [upstream repository](https://github.com/dl1683/irys-stateful-swarms/tree/4015f9b56a351e6428232879f20391ea8e6c4ecb).
- The published Blackboard npm 0.2.4 exposed the legacy tool set and was removed from Dissentra dependencies. The pinned upstream solo bundle is served over local stdio, with scoped paths and bounded arguments and heap. Its upstream lock includes a Zod version in the range covered by GHSA-mrhx-c7xc-m3w5. This is an open upstream availability risk. Release should re-evaluate when a compatible patched build is available.
- The isolated OmniRoute dependency audit reported one high-severity package finding in DOMPurify and eight low-severity package findings. The demonstration used a headless, authenticated loopback instance. The standalone Dissentra installation does not include OmniRoute's dependency tree. [Audit summary](evidence/omni-audit-summary.json)
- The optional public-source architecture fixture includes short excerpts from official documentation. [SQLite WAL](https://sqlite.org/wal.html), [SQLite over a network](https://sqlite.org/useovernet.html), [PostgreSQL architecture](https://www.postgresql.org/docs/19/tutorial-arch.html).

ModelVerse adds pypdf 7.4.2 under BSD-3-Clause for bounded text-layer extraction. The parser process receives only the authorized document and a restricted OS environment. The repository retains historical Irys and OmniRoute advisory records and runs the optional gateway on loopback for its live probe. [pypdf source](https://github.com/py-pdf/pypdf)

## ModelVerse 1.0 RC2 Showcase Additions

| Component | Version / Source | License and use |
| --- | --- | --- |
| React / ReactDOM | 19.x (`web-rc2/package.json`) | MIT. Interactive read-only showcase and recorded replay explorer. |
| lucide-react | 0.475.x | ISC. Crisp outline UI icons (paired with text labels). |
| esbuild | 0.25.12 | MIT. ARM64-compatible bundler producing modular `docs/` and offline `submission/replay/`. |
| Space Grotesk | `@fontsource/space-grotesk` | SIL OFL 1.1. Self-hosted geometric display typeface (RC2). |
| Bricolage Grotesque | `@fontsource/bricolage-grotesque` | SIL OFL 1.1. Self-hosted expressive display typeface (RC3). |
| Outfit | `@fontsource/outfit` | SIL OFL 1.1. Self-hosted clean sans-serif body/UI typeface (RC3). |
| Inter | `@fontsource/inter` | SIL OFL 1.1. Self-hosted UI sans-serif typeface. |
| JetBrains Mono | `@fontsource/jetbrains-mono` | SIL OFL 1.1. Self-hosted monospace typeface for IDs, locators, and hashes. |
| Blender | 4.5.18 LTS (Microsoft Store ARM64) | GPL (build-time tool only). Renders original procedural 3D animations under `blender/`. |
| FFmpeg / FFprobe | 9.1-full_build | GPL/LGPL (build-time encoder). Produces silent WebM (VP9), H.264 MP4, and WebP posters. |

## ModelVerse 1.0 RC4 Additions (Optional / Build-Time Tested)

| Component | Tested version | License and use |
| --- | --- | --- |
| `pdfplumber` | `0.11.11` (optional runtime) | MIT. Bounded table & bounding-box extraction inside isolated PDF subprocess; falls back gracefully to `pypdf 7.4.2` if absent. |
| `python-pptx` | `1.0.2` (build-time only) | MIT. Generates editable 5-slide `submission/ModelVerse-RC4-Pitch.pptx`. |
| `reportlab` | `5.2.0` (build/test-time only) | BSD. Generates 5-page `submission/ModelVerse-RC4-Pitch.pdf` and test PDF fixtures. |
| `hypothesis` | attempted `6.179.0` (removed) | Uninstalled on Windows ARM64 because Smart App Control blocked unsigned `_native` DLL; replaced by deterministic seeded pure-Python property tests in `tests/test_rc4_suite.py`. |
