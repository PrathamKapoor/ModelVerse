# ModelVerse 1.0 RC5.2 — Judge Guide (2-Minute Path)

**Core question:** *What should change when new evidence invalidates a previously approved decision?*

1. **Open the live public replay:** [`https://modelverse.prathkap.in/`](https://modelverse.prathkap.in/) (or extract [`ModelVerse-RC5.2-Offline-Replay.zip`](ModelVerse-RC5.2-Offline-Replay.zip) offline). Zero API keys or live inference required.
2. **Walk the 6-station Decision Factory (`#factory`):** Use Prev/Next, Step play, or keyboard `Arrow`/`Home`/`End` across `01 Ingest → 02 Trace → 03 Compare → 04 Deliberate → 05 Review → 06 Reopen` (optional *"3D study"* opens the Blender clips).
3. **Inspect the Evidence Origin Graph (`#evidence`):** S1 and S2 both merge into one shared **OmniScale Bulletin Q3** origin (counted `1×`, not `2×`). Toggle between SVG Graph and accessible List view; inspect SHA-256 digests and passages.
4. **Trigger the Threshold Ruler (`#threshold-moment`):** Switch between `v1 · 212 jobs/hr` (`pass`, historic approval at Irys revision 67) and `Add S4 · 192 jobs/hr` (`−20` delta, `8` below `200` floor, explicit **`Unresolved · Approval blocked`**).
5. **Inspect the Replay Workbench & Council (`#replay`):** Compare Version 1 vs Version 2, open the 3-column semantic **Council** debate table (with shared model-family disclosure), export version-bound JSON/Markdown memos, and review the dark **Irys Archive Lineage** (`#archive`, stale approval → **HTTP 409**).
6. **Verify engineering & live comparative proof:**
   - [RC5.1 Findings Closure Ledger (`E-R5-01..14`, `U-R5-01..06`)](rc51-findings-ledger.md)
   - [Live 6-case free NVIDIA evaluation](rc51-challenge-report.json) (`deterministic_quorum`: `6/6`, `0` calls; `single_live`: `5/6`, `1` false advance on `CH05` duplicate DOI; `adaptive_live`: `3/6`, `0` calls on CH01/03/04, `0` false advances)
   - [Release Summary RC5.2](RELEASE-RC52.md) (`132 passed, 0 skipped`, `96/96` numeric stress matrix, `0/8` backend drift)

For the full executable backend (real `pdfplumber` tables, adaptive routing, atomic SQLite outbox + Blackboard 1.1.0 MCP, isolated 7-route RC5.3 runtime pool), clone `modelverse-rc5.3`, see [`docs/rc53-runtime-setup.md`](../docs/rc53-runtime-setup.md), and run `python -m modelverse` locally on `http://127.0.0.1:8765`.
