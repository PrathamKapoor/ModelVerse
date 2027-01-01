"""Build and verify the ModelVerse 1.0 RC3 React showcase & read-only replay.

Usage:
  python scripts/build_static_replay.py            # export validated replay data + build docs/ & submission/replay/
  python scripts/build_static_replay.py --check    # verify committed outputs, manifest, bundles, and .nojekyll marker
  python scripts/build_static_replay.py --check --mount  # also verify hosted & offline bundles mount in headless Chromium
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web-rc2"
DOCS_INDEX = ROOT / "docs" / "index.html"
OFFLINE_INDEX = ROOT / "submission" / "replay" / "index.html"
PAGES_MARKER = ROOT / "docs" / ".nojekyll"
REQUIRED_CLIPS = (
    "clip-a-intake",
    "clip-b-independent",
    "clip-c-challenge",
    "clip-d-assemble",
    "clip-e-reopen",
)

sys.path.insert(0, str(ROOT / "scripts"))
import export_rc2_replay_data  # noqa: E402


def verify_outputs(root: Path = ROOT, check_data: bool = True) -> None:
    """Validate hosted (docs/) and offline (submission/replay/) bundles against inert shells and corrupt assets."""
    docs_dir = root / "docs"
    offline_dir = root / "submission" / "replay"
    docs_index = docs_dir / "index.html"
    offline_index = offline_dir / "index.html"
    pages_marker = docs_dir / ".nojekyll"

    if check_data:
        expected = json.dumps(export_rc2_replay_data.build(), indent=2, ensure_ascii=False) + "\n"
        data_path = root / "web-rc2" / "src" / "data" / "replayData.json"
        if not data_path.is_file() or data_path.read_text(encoding="utf-8") != expected:
            raise SystemExit("web-rc2/src/data/replayData.json differs from validated live captures.")

    for path in (docs_index, offline_index):
        if not path.is_file() or path.stat().st_size < 400:
            raise SystemExit(f"Missing or incomplete replay build artifact: {path.relative_to(root)}")
        text = path.read_text(encoding="utf-8")
        if "ModelVerse" not in text or 'id="root"' not in text:
            raise SystemExit(f"Unexpected markup in {path.relative_to(root)}")
        for forbidden in ("#ff6b00", "nvapi-", "ADAPTION_API_KEY", "ADAPTION_1_API_KEY"):
            if forbidden.lower() in text.lower():
                raise SystemExit(f"Forbidden token {forbidden!r} found in {path.relative_to(root)}")

    # Hosted bundle must reference app.js + app.css that actually contain React mount logic (reject inert stubs).
    docs_html = docs_index.read_text(encoding="utf-8")
    if not re.search(r"<script[^>]+src=[\"']\./assets/app\.js[\"']", docs_html):
        raise SystemExit("docs/index.html does not load ./assets/app.js.")
    if not re.search(r"<link[^>]+href=[\"']\./assets/app\.css[\"']", docs_html):
        raise SystemExit("docs/index.html does not load ./assets/app.css.")

    app_js = docs_dir / "assets" / "app.js"
    app_css = docs_dir / "assets" / "app.css"
    if not app_js.is_file() or app_js.stat().st_size < 100_000:
        raise SystemExit("docs/assets/app.js is missing or suspiciously small (possible inert stub).")
    js_text = app_js.read_text(encoding="utf-8")
    for marker in ("Why did this approval reopen", "ModelVerse"):
        if marker not in js_text:
            raise SystemExit(f"docs/assets/app.js is missing expected application marker: {marker!r}")
    if not app_css.is_file() or app_css.stat().st_size < 10_000:
        raise SystemExit("docs/assets/app.css is missing or suspiciously small.")

    # Offline bundle must inline substantial JS with real mount logic (not an HTML shell).
    offline_html = offline_index.read_text(encoding="utf-8")
    if offline_index.stat().st_size < 150_000 or "<script" not in offline_html:
        raise SystemExit("submission/replay/index.html is missing inlined application script.")
    for marker in ("Why did this approval reopen", "ModelVerse"):
        if marker not in offline_html:
            raise SystemExit(f"submission/replay/index.html is missing expected application marker: {marker!r}")

    # Media manifest & required clips must exist and be non-empty in BOTH docs/media and submission/replay/media.
    manifest_path = docs_dir / "media" / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit("docs/media/manifest.json is missing.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, list) or not manifest:
        raise SystemExit("docs/media/manifest.json must be a non-empty list.")
    for base_media in (docs_dir / "media", offline_dir / "media"):
        for clip in REQUIRED_CLIPS:
            for ext in (".mp4", ".webm", "-poster.webp"):
                media_file = base_media / f"{clip}{ext}"
                if not media_file.is_file() or media_file.stat().st_size < 1000:
                    raise SystemExit(f"Missing or corrupt media asset: {media_file.relative_to(root)}")

    if not pages_marker.is_file() or pages_marker.read_bytes() != b"":
        raise SystemExit("docs/.nojekyll must be an empty file.")


def verify_mount() -> None:
    """Confirm both hosted docs/ and offline submission/replay/index.html mount cleanly in Chromium."""
    script = r"""
const assert = require("node:assert/strict");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
const root = process.cwd();
const docs = path.join(root, "docs");
const MIME = {".html":"text/html",".js":"application/javascript",".css":"text/css",".webp":"image/webp",".mp4":"video/mp4",".webm":"video/webm",".woff2":"font/woff2",".json":"application/json"};
(async () => {
  const srv = http.createServer((req, res) => {
    const p = (req.url || "/").split("?")[0];
    const f = path.join(docs, p === "/" ? "index.html" : p.replace(/^\/+/, ""));
    if (!f.startsWith(docs) || !fs.existsSync(f)) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, {"Content-Type": MIME[path.extname(f)] || "application/octet-stream"});
    fs.createReadStream(f).pipe(res);
  });
  await new Promise((r) => srv.listen(0, "127.0.0.1", r));
  const browser = await chromium.launch({headless: true});
  try {
    const p1 = await browser.newPage();
    const e1 = []; p1.on("pageerror", (e) => e1.push(e.message));
    await p1.goto(`http://127.0.0.1:${srv.address().port}`, {waitUntil: "domcontentloaded"});
    await p1.getByRole("heading", {name: /Why did this approval reopen/i}).waitFor();
    assert.deepEqual(e1, []);
    const p2 = await browser.newPage();
    const e2 = []; p2.on("pageerror", (e) => e2.push(e.message));
    await p2.goto(pathToFileURL(path.join(root, "submission/replay/index.html")).href, {waitUntil: "domcontentloaded"});
    await p2.getByRole("heading", {name: /Why did this approval reopen/i}).waitFor();
    assert.deepEqual(e2, []);
  } finally { await browser.close(); srv.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
"""
    subprocess.run(["node", "-e", script], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify replay outputs without rebuilding.")
    parser.add_argument("--mount", action="store_true", help="Also mount hosted and offline builds in Chromium.")
    args = parser.parse_args()
    if args.check:
        verify_outputs()
        if args.mount:
            verify_mount()
        print("RC3 static replay check passed.")
        return
    export_rc2_replay_data.main()
    subprocess.run(["node", "build.mjs"], cwd=WEB_DIR, check=True)
    verify_outputs()
    if args.mount:
        verify_mount()
    print("RC3 static replay built and verified.")


if __name__ == "__main__":
    main()
