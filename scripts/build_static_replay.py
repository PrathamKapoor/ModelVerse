"""Produce a standalone read-only replay from the recorded synthetic dossier."""

import argparse
from html import escape
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DESTINATIONS = (
    ROOT / "submission" / "replay" / "index.html",
    ROOT / "docs" / "index.html",
)
PAGES_MARKER = ROOT / "docs" / ".nojekyll"


def capture(file_name):
    return json.loads((ROOT / "evidence" / file_name).read_text(encoding="utf-8-sig"))


def text(value):
    return escape(str(value))


def measurement_rows(disputes):
    rows = []
    for dispute in disputes:
        for kind, readings in (("Reported", dispute["reports"]), ("Primary", dispute["primary"])):
            for reading in readings:
                reference = f"{reading['source']} · {reading['locator']}"
                rows.append(
                    f"<tr><td>{kind}</td><td>{text(reference)}</td>"
                    f"<td>{text(reading['quote'])}</td></tr>"
                )
    return "".join(rows)


def constraint_rows(record):
    rows = []
    for rule in record["artifacts"]["verification"]["constraints"]:
        if rule["status"] == "pass" and rule["candidate"] != record["decision"]["selected"]:
            continue
        requirement = f"{rule['op']} {rule['limit']:g} {rule['unit']}"
        rows.append(
            f"<tr><td>{text(rule['candidate'])}</td><td>{text(rule['metric'])}</td>"
            f"<td>{text(requirement)}</td><td>{text(rule['status'].title())}</td></tr>"
        )
    return "".join(rows)


def render():
    original = capture("candidate-reviewed.json")
    revised = capture("candidate-revised.json")
    proof = capture("candidate-revision-proof.json")
    first_decision = original["decision"]
    newer_decision = revised["decision"]
    initial_board = original["irys"]
    reopened = proof["parent_reconciliation"]
    assert proof["synthetic"] and original["request"]["synthetic"] and revised["request"]["synthetic"]
    assert proof["first_run"] == original["id"] and proof["revised_run"] == revised["id"]
    assert proof["prior_approval_preserved"] and proof["prior_decision_digest_unchanged"]
    assert original["review"]["dossier_digest"] == first_decision["digest"]
    source_rows = measurement_rows(original["artifacts"]["verification"]["measurement_disputes"])
    original_rows = constraint_rows(original)
    updated_rows = constraint_rows(revised)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>ModelVerse · Recorded procurement replay</title>
<style>
:root {{ font-family: system-ui,sans-serif; color: #171a2b; background: #f5f3ee; line-height: 1.65; }}
body {{ margin: 0; }} main {{ width: min(92%, 58rem); margin: 2rem auto 5rem; }}
h1, h2 {{ line-height: 1.15; }} h1 {{ font-family: Georgia,serif; font-size: clamp(2.1rem,6vw,3.7rem); }}
h2 {{ font-size: clamp(1.4rem,4vw,2rem); }} section {{ margin: 2rem 0; padding-top: 1.6rem; border-top: 1px solid #928fa0; }}
nav a {{ margin-right: 1rem; }} a {{ color: #30226a; }} a:focus-visible {{ outline: 3px solid #30226a; outline-offset: 3px; }}
table {{ width: 100%; border-collapse: collapse; overflow-wrap: anywhere; }}
th,td {{ padding: 0.55rem; border-bottom: 1px solid #c4bfcb; text-align: left; vertical-align: top; }}
caption {{ text-align: left; font-weight: 700; margin: .5rem 0; }}
.notice {{ background: #e8e1f6; color: #25184e; padding: .75rem 1rem; border-left: 5px solid #4b2f8d; }}
code {{ overflow-wrap: anywhere; }} summary {{ cursor: pointer; font-weight: 700; }}
@media (max-width: 420px) {{ th,td {{ padding: .4rem; }} table {{ font-size: .9rem; }} }}
</style>
</head>
<body>
<main>
<header>
<p><strong>ModelVerse</strong></p>
<h1>{text(original['title'])}</h1>
<p class="notice"><strong>Recorded replay.</strong> Read-only synthetic dossier captured during an earlier run. Opening this file makes no model calls or board changes.</p>
<nav aria-label="Replay sections"><a href="#evidence">Evidence</a> <a href="#original">Original decision</a> <a href="#revision">Reopened decision</a></nav>
</header>
<section id="evidence">
<h2>Evidence and source origin</h2>
<p>Reports S1 and S2 trace to OmniScale Bulletin Q3. S3 is the independent primary lab measurement. The discrepancy remains marked as scope unresolved.</p>
<table><caption>Measurement dispute</caption><thead><tr><th scope="col">Kind</th><th scope="col">Locator</th><th scope="col">Recorded passage</th></tr></thead><tbody>{source_rows}</tbody></table>
</section>
<section id="original">
<h2>Version {text(original['version'])} · {text(first_decision['selected'])} selected</h2>
<p>{text(first_decision['recommendation'])}</p>
<table><caption>Decisive requirements</caption><thead><tr><th scope="col">Candidate</th><th scope="col">Metric</th><th scope="col">Limit</th><th scope="col">Result</th></tr></thead><tbody>{original_rows}</tbody></table>
<p>Approval: {text(original['review']['decision'])}. Original Blackboard revision: {text(initial_board['revision'])}.</p>
</section>
<section id="revision">
<h2>Version {text(revised['version'])} · {text(newer_decision['verdict'].title())}</h2>
<p>New primary measurement: {text(proof['case'])}</p>
<p>{text(newer_decision['recommendation'])}</p>
<table><caption>Requirements after revision</caption><thead><tr><th scope="col">Candidate</th><th scope="col">Metric</th><th scope="col">Limit</th><th scope="col">Result</th></tr></thead><tbody>{updated_rows}</tbody></table>
<p>Parent Blackboard revision {text(reopened['revision'])} reopened records {text(', '.join(reopened['reopened_decisions']))}. The prior approval and decision digest were retained.</p>
<details><summary>Captured board receipts</summary>
<p>Parent board: <code>{text(reopened['parent_board_id'])}</code><br>Reopened packet: <code>{text(reopened['packet_id'])}</code></p>
<p>Child board: <code>{text(revised['irys']['board_id'])}</code><br>Child revision: {text(revised['irys']['revision'])}<br>Child packet: <code>{text(revised['irys']['packet_id'])}</code></p>
<p>Approved decision digest: <code>{text(first_decision['digest'])}</code></p>
</details>
</section>
<footer><p>Capture sources: <code>candidate-reviewed.json</code>, <code>candidate-revised.json</code>, <code>candidate-revision-proof.json</code>.</p></footer>
</main>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed replay is byte-identical.")
    options = parser.parse_args()
    content = render().encode("utf-8")
    if options.check:
        for path in DESTINATIONS:
            if not path.is_file() or path.read_bytes() != content:
                raise SystemExit(f"{path.relative_to(ROOT)} differs from the recorded captures.")
        if not PAGES_MARKER.is_file() or PAGES_MARKER.read_bytes():
            raise SystemExit("The Pages marker must be an empty .nojekyll file.")
        return
    for path in DESTINATIONS:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    PAGES_MARKER.write_bytes(b"")


if __name__ == "__main__":
    main()
