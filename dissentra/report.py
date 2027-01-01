"""Plain-text-derived reports with escaped, portable audit appendices."""
import html
import json
import re


def sections(run):
    decision = run.get("decision") or {}
    verification = run.get("artifacts", {}).get("verification", {})
    yield "Investigation", [
        run["objective"], f"Run {run['id']} | Version {run['version']} | {run['status']}",
        "Controlled synthetic dossier" if run["request"].get("synthetic") else "Investigation dossier",
        *(["Recorded replay. No live inference or state updates occur in this view."] if run.get("replay") else []),
    ]
    yield "Advisory decision", [
        decision.get("recommendation", "A decision has not yet been produced."),
        f"Verdict: {decision.get('verdict', 'pending')}",
        *([f"Human review: {run['review']['decision']}"] if run.get("review") else []),
    ]
    if verification:
        yield "Hard constraints", [
            f"{item['candidate']} | {item['metric']} | {item['status']} | {item['reason']}"
            for item in verification.get("constraints", [])
        ]
        yield "Source origins and measurement discrepancies", [
            *[f"{source['source']} | {source['status']} | {source['basis']}"
              for source in verification.get("origins", [])],
            *[f"{row['candidate']} | {row['metric']} | {row['reason']}"
              for row in verification.get("measurement_disputes", [])],
        ]
        yield "Claim verification", [
            f"{claim['id']} | {claim['status']} | {claim['statement']}"
            for claim in verification.get("claims", [])
        ]
    yield "Objections and uncertainty", [
        *decision.get("uncertainties", []),
        *[row["objection"] for row in decision.get("peer_objections", []) if row.get("objection")],
    ]
    receipt = run.get("irys", {})
    yield "Blackboard custody", [
        f"{receipt.get('status', 'pending')} | Board {receipt.get('board_id', 'pending')} | Revision {receipt.get('revision', 'pending')}"
    ]


def rendered_html(run):
    title = html.escape(run["title"])
    body = []
    for heading, rows in sections(run):
        if rows:
            items = "".join(f"<li>{html.escape(str(row))}</li>" for row in rows)
            body.append(f"<section><h2>{heading}</h2><ul>{items}</ul></section>")
    appendix = html.escape(json.dumps(run, indent=2, ensure_ascii=False))
    return (f"<!doctype html><html lang='en'><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width'><title>{title}</title>"
            f"<main><h1>{title}</h1>{''.join(body)}"
            f"<details><summary>Complete machine-readable audit</summary><pre>{appendix}</pre></details>"
            "</main></html>")


def markdown_literal(value):
    escaped = html.escape(str(value).replace("\r", " ").replace("\n", " "))
    return re.sub(r"([\\`*_\[\]()#!|])", r"\\\1", escaped)


def rendered_markdown(run):
    pieces = ["# " + markdown_literal(run["title"])]
    for heading, rows in sections(run):
        if rows:
            pieces.append(f"## {heading}\n\n" + "\n".join(f"- {markdown_literal(row)}" for row in rows))
    safe_json = json.dumps(run, ensure_ascii=False, indent=2).replace("<", r"\u003c").replace("`", r"\u0060")
    pieces.append("## Complete audit\n\n```json\n" + safe_json + "\n```")
    return "\n\n".join(pieces) + "\n"
