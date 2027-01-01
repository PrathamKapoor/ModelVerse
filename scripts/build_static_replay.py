"""Build and verify the ModelVerse 1.0 RC2 React showcase & read-only replay.

Usage:
  python scripts/build_static_replay.py          # export validated replay data + build docs/ & submission/replay/
  python scripts/build_static_replay.py --check  # verify committed outputs and .nojekyll marker exist and are valid
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web-rc2"
DOCS_INDEX = ROOT / "docs" / "index.html"
OFFLINE_INDEX = ROOT / "submission" / "replay" / "index.html"
PAGES_MARKER = ROOT / "docs" / ".nojekyll"

sys.path.insert(0, str(ROOT / "scripts"))
import export_rc2_replay_data  # noqa: E402


def verify_outputs() -> None:
    expected = json.dumps(export_rc2_replay_data.build(), indent=2, ensure_ascii=False) + "\n"
    data_path = WEB_DIR / "src" / "data" / "replayData.json"
    if not data_path.is_file() or data_path.read_text(encoding="utf-8") != expected:
        raise SystemExit("web-rc2/src/data/replayData.json differs from validated live captures.")
    for path in (DOCS_INDEX, OFFLINE_INDEX):
        if not path.is_file() or path.stat().st_size < 400:
            raise SystemExit(f"Missing or incomplete replay build artifact: {path.relative_to(ROOT)}")
        text = path.read_text(encoding="utf-8")
        if "ModelVerse" not in text or "id=\"root\"" not in text:
            raise SystemExit(f"Unexpected markup in {path.relative_to(ROOT)}")
    for asset in (ROOT / "docs" / "assets" / "app.js", ROOT / "docs" / "assets" / "app.css"):
        if not asset.is_file() or asset.stat().st_size < 1000:
            raise SystemExit(f"Missing built asset: {asset.relative_to(ROOT)}")
    if not PAGES_MARKER.is_file() or PAGES_MARKER.read_bytes() != b"":
        raise SystemExit("docs/.nojekyll must be an empty file.")
    # Ensure no API key patterns or orange hex values leaked into built HTML
    for path in (DOCS_INDEX, OFFLINE_INDEX):
        content = path.read_text(encoding="utf-8")
        for forbidden in ("#ff6b00", "nvapi-", "ADAPTION_API_KEY", "ADAPTION_1_API_KEY"):
            if forbidden.lower() in content.lower():
                raise SystemExit(f"Forbidden token {forbidden!r} found in {path.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify replay outputs without rebuilding.")
    args = parser.parse_args()
    if args.check:
        verify_outputs()
        print("RC2 static replay check passed.")
        return
    export_rc2_replay_data.main()
    subprocess.run(["node", "build.mjs"], cwd=WEB_DIR, check=True)
    verify_outputs()
    print("RC2 static replay built and verified.")


if __name__ == "__main__":
    main()
