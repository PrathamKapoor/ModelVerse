# ModelVerse 1.0 RC2 — Design Reference & Asset Provenance

## Visual Direction (Locked)
- **Theme:** *The Decision Factory* — playful, porcelain/lilac/violet/ink miniature 3D toy workshop assembling accountable decisions (not manufacturing robots).
- **Superseded:** Earlier orange/black (`#ff6b00`) RC2 drafts and dark industrial mockups are obsolete and replaced.
- **Reference study notes:**
  - **Observed facts (ChainGPT Labs reference, Jan 1 2027 brief):** Airy light gray architectural grid canvas, geometric display lettering, physical miniature 3D objects, prerendered muted looping videos (no runtime WebGL canvas required).
  - **Original ModelVerse execution:** Completely original porcelain rounded cuboid orchestrator mascot (with tilted lilac adornment block), distinct rounded model-seat silhouettes (lilac cube, violet plus with tiny rounded glasses), straight two-roller conveyor with rotating offset-pin hubs and continuous scrolled rubber tread, frosted lavender evidence tiles with raised geometric icons, hinged violet separator gate, and stacked v1/v2 revision plates.
  - **Zero copied assets:** No third-party meshes, videos, textures, logos, glyphs, or proprietary layouts reused.

## Locked Color Tokens
| Token | Hex | Role |
|---|---|---|
| `canvas` | `#E2E2E2` | Architectural light neutral backdrop + studio cyclorama |
| `surface` | `#F5F5F5` | Panels, porcelain machinery & mascot body |
| `ink` | `#171717` | Display headline, UI text, selective inverted-hull outlines |
| `grid` | `#B4B4B4` | Fine architectural 1px grid divisions |
| `muted` | `#55555B` | Secondary readable copy (AA compliant) |
| `lavender` | `#DCD0FF` | Frosted translucent evidence & active selection highlights |
| `lilac` | `#B8A2F0` | Primary brand accent, mascot feet/adornment, seat shapes |
| `violet` | `#8E6BD8` | Secondary seat shapes, hinged gate, fixtures |
| `deep-violet` | `#7350C2` | Primary CTA (white text, WCAG AA 5.7:1) & v2 revision slab |

Semantic red/amber/green/gray markers are used strictly for actual verification findings/disputes and always paired with icons + geometric shapes + text.

## Asset & Dependency Provenance
- **3D Renderer:** Blender `4.5.18 LTS` (official Microsoft Store signed ARM64 package `BlenderFoundation.Blender4.5LTS_4.5.18.0_arm64__ppwjx1n5r4v9t`), `BLENDER_EEVEE_NEXT`, `AgX` view transform. Source scripts under `blender/`.
- **Video Encoder:** FFmpeg `9.1-full_build`, silent VP9 WebM + H.264 MP4 (`yuv420p`, `+faststart`, zero audio streams) + WebP posters.
- **Fonts (self-hosted OFL):** `@fontsource/space-grotesk`, `@fontsource/inter`, `@fontsource/jetbrains-mono` (SIL Open Font License 1.1).
- **UI Icons:** `lucide-react` (ISC License).
- **Frontend Stack:** React `19`, TypeScript `5.7`, `esbuild` `0.25.12` (ARM64 Smart-App-Control compatible bundler).
- **Data Integrity:** All replay dossiers, SHA-256 digests, quotes, approvals, and Irys Blackboard receipts come directly from `evidence/modelverse-live/` and `evidence/modelverse-quorum-benchmark.json`.
