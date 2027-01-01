"""Quote integrity, origin audit, constraint evaluation and evidence gate."""
from decimal import Decimal
from bisect import bisect_right
from difflib import SequenceMatcher
import hashlib
import re


def hash_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def build_sources(inputs):
    sources = []
    for index, raw in enumerate(inputs, start=1):
        text = raw.get("text", "")
        starts = raw.get("pdf_page_starts") or []
        passages = []
        for line, excerpt in enumerate(text.splitlines(), 1):
            if not excerpt.strip():
                continue
            page = bisect_right(starts, line)
            locator = f"P{page}:L{line - starts[page - 1] + 1}" if page else f"L{line}"
            passages.append({"locator": locator, "excerpt": excerpt, "hash": hash_text(excerpt)})
        sources.append({**raw, "id": f"S{index}", "version": 1, "hash": hash_text(text),
                        "passages": passages, "access": raw.get("access", "full")})
    return sources


def normalized(text):
    return " ".join(text.casefold().split())


def publication_id(identifier):
    value = normalized(identifier or "")
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:"):
        if value.startswith(prefix):
            return "doi:" + value.removeprefix(prefix).strip()
    return value


def origin_audit(sources):
    groups = {source["id"]: source["id"] for source in sources}
    metadata = {}
    keys = {}
    for source in sources:
        origin = source.get("origin") or ""
        basis = source.get("origin_basis") or ""
        identifier = publication_id(source.get("identifier"))
        proven = bool(origin and basis and basis in source["text"] and normalized(origin) in normalized(basis)
                      and source["access"] == "full")
        identity = [("content", source["hash"])] if source["text"] and source["access"] == "full" else []
        if identifier:
            identity.append(("identifier", identifier))
        if proven:
            identity.append(("origin", normalized(origin)))
        for key in identity:
            prior = keys.setdefault(key, source["id"])
            first, second = groups[prior], groups[source["id"]]
            if first != second:
                for item, group in groups.items():
                    if group == second:
                        groups[item] = first
        metadata[source["id"]] = (proven, basis, identity)
    counts = {group: list(groups.values()).count(group) for group in set(groups.values())}
    documented = {groups[source_id] for source_id, info in metadata.items() if info[0]}
    result = []
    for source in sources:
        source_id = source["id"]
        group = groups[source_id]
        proven, basis, _ = metadata[source_id]
        if group in documented:
            status = "known"
            basis = basis if proven else "Same content hash or source identifier as a documented origin."
        elif counts[group] > 1:
            status, basis = "unknown", "Duplicate content or publication identifier. The upstream origin is unknown."
        else:
            sample = normalized(source["text"])[:1500]
            probable = len(sample) >= 80 and any(
                other["id"] != source_id and other["access"] == "full" and
                SequenceMatcher(None, sample, normalized(other["text"])[:1500]).ratio() >= .90
                for other in sources)
            status = "probable" if probable else "unknown"
            basis = "Similar wording. Shared origin needs review." if probable else "Independent origin is not documented."
        result.append({"source": source_id, "group": group if status == "known" or counts[group] > 1 else None,
                       "status": status, "basis": basis, "shared": counts[group] > 1})
    return result


def passages_of(sources):
    return {(source["id"], passage["locator"]): passage["excerpt"]
            for source in sources if source["access"] == "full" for passage in source["passages"]}


def verify_claims(sources, claims, assessments, origins):
    passages = passages_of(sources)
    root = {row["source"]: row for row in origins}
    kind = {source["id"]: source.get("kind") for source in sources}
    results = []
    for claim in claims:
        relevant = [item for item in assessments if item.get("claim_id") == claim["id"]]
        entries = {}
        for item in [*claim.get("links", []), *relevant]:
            key = tuple(item.get(field) for field in ("source", "locator", "quote"))
            if not all(isinstance(part, str) for part in key):
                continue
            entry = entries.setdefault(key, [])
            if "semantic" in item:
                entry.append(item)
        links = []
        for (source, locator, quote), judgments in entries.items():
            integrity = bool(quote.strip() and quote in passages.get((source, locator), ""))
            semantic = {j["semantic"] for j in judgments} if integrity else set()
            answer = next(iter(semantic)) if len(semantic) == 1 else "disputed" if semantic else "unknown"
            links.append({"source": source, "locator": locator, "quote": quote, "integrity": "pass" if integrity else "fail",
                          "semantic": answer, "reason": " ".join(j.get("reason", "") for j in judgments)})
        supporting = [link for link in links if link["semantic"] == "supported"]
        opposing = any(link["semantic"] in {"contradicted", "disputed"} for link in links)
        known_roots = sorted({root[link["source"]]["group"] for link in supporting
                              if root[link["source"]]["status"] == "known"})
        strong = any(kind.get(link["source"]) == "primary" for link in supporting) or len(known_roots) >= 2
        if claim.get("type") == "hypothesis":
            status = "hypothesis"
        elif opposing:
            status = "disputed" if supporting or any(link["semantic"] == "disputed" for link in links) else "contradicted"
        elif strong:
            status = "supported"
        elif supporting or any(link["semantic"] == "insufficient" for link in links):
            status = "insufficient"
        else:
            status = "unverified"
        results.append({**claim, "status": status, "links": links, "known_roots": known_roots})
    return results


def measurement_rows(sources, candidate, constraint, kind="primary"):
    """Require an unambiguous candidate, metric, signed value and unit in one primary passage."""
    label = r"\s+".join(re.escape(token) for token in f"{candidate} {constraint['metric']}".split())
    unit = re.escape(constraint["unit"])
    end = r"\s*[.]?\s*$" if kind == "primary" else r"\s*(?:$|\.)"
    pattern = re.compile(rf"^\s*{label}\s*[:=]\s*(?P<value>[+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*{unit}{end}", re.I)
    rows = []
    for source in sources:
        if source["access"] != "full" or source.get("kind") != kind:
            continue
        for passage in source["passages"]:
            match = pattern.match(passage["excerpt"])
            if not match:
                continue
            value = Decimal(match.group("value"))
            if not value.is_finite() or value.adjusted() > 12:
                continue
            rows.append({"source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                         "value": str(value)})
    return rows


def constraint_result(sources, candidate, constraint):
    rows = measurement_rows(sources, candidate, constraint)
    result = {**constraint, "candidate": candidate, "limit": constraint["value"], "evidence": rows,
              "value": None, "source": None}
    values = {Decimal(row["value"]) for row in rows}
    if len(values) != 1:
        reason = "Primary passages give conflicting values." if rows else "No unambiguous primary measurement matches this criterion."
        return {**result, "status": "unknown", "reason": reason}
    value = values.pop()
    limit = Decimal(str(constraint["value"]))
    check = {"<=": value <= limit, ">=": value >= limit, "==": value == limit}[constraint["op"]]
    return {**result, "status": "pass" if check else "fail", "value": str(value), "source": rows[0]["source"],
            "reason": f"Measured {value} {constraint['unit']} against {constraint['op']} {limit}."}


def audit(sources, candidates, constraints, claims, assessments, measurements=()):
    origins = origin_audit(sources)
    ledger = verify_claims(sources, claims, assessments, origins)
    matrix = [constraint_result(sources, candidate, constraint)
              for candidate in candidates for constraint in constraints]
    disputes = []
    for row in matrix:
        if not row["evidence"]:
            continue
        reports = measurement_rows(sources, row["candidate"], row, kind="report")
        primary_values = {Decimal(item["value"]) for item in row["evidence"]}
        differences = [item for item in reports if Decimal(item["value"]) not in primary_values]
        if differences:
            disputes.append({"candidate": row["candidate"], "metric": row["metric"], "primary": row["evidence"],
                             "reports": differences, "status":"scope_unresolved",
                             "reason":"Published values differ. Comparability of measurement conditions is unresolved."})
    excluded = []
    provisional = []
    eligible = []
    for candidate in candidates:
        checks = [row["status"] for row in matrix if row["candidate"] == candidate]
        if "fail" in checks:
            excluded.append(candidate)
        elif "unknown" in checks:
            provisional.append(candidate)
        else:
            eligible.append(candidate)
    return {"origins": origins, "claims": ledger, "constraints": matrix, "measurement_disputes": disputes, "candidates": candidates,
            "eligible": eligible, "provisional": provisional, "excluded": excluded,
            "measurement_format": "Candidate metric: value unit"}


def decide(verification, revisions, research, version):
    eligible = verification["eligible"]
    unresolved = [claim for claim in verification["claims"] if claim["material"] and claim["status"] != "supported"]
    known = {normalized(candidate): candidate for candidate in verification["candidates"]}
    positions = [(row, known.get(normalized(row.get("position") or ""))) for row in revisions]
    counts = {candidate: sum(position == candidate for _, position in positions) for candidate in eligible}
    favored = [candidate for candidate in eligible if counts[candidate] == max(counts.values(), default=0)]
    dependent = [claim for claim in unresolved if not claim.get("candidate") or claim["candidate"] in eligible]
    supported_candidates = {claim.get("candidate") for claim in verification["claims"] if claim["status"] == "supported"}
    selected = favored[0] if len(favored) == 1 else None
    verified_basis = selected and (bool(verification["constraints"]) or selected in supported_candidates)
    if not verified_basis or (dependent and not verification["constraints"]):
        selected = None
    verdict = ("qualified" if dependent else "supported") if selected else "blocked"
    recommendation = (f"Advance {selected} for advisory human review." if selected else
                      "Abstain until the unresolved constraints, evidence or candidate tie are addressed.")
    addressed = []
    for claim in unresolved:
        addressed.append(f"{claim['id']} ({claim['status']}): {claim['statement']}")
    selected_rows = [row for row in verification["constraints"] if row["candidate"] == selected]
    selected_claims = [claim for claim in verification["claims"]
                       if claim["candidate"] == selected and claim["status"] == "supported"]
    references = sorted({row["source"] for row in selected_rows if row.get("source")} |
                        {link["source"] for claim in selected_claims for link in claim["links"]
                         if link["semantic"] == "supported"})
    rubric = [
        {"criterion": "Novelty evidence", "weight": 25, "assessment": "unknown",
         "basis": "The available corpus does not establish novelty."},
        {"criterion": "Problem and rubric fit", "weight": 25, "assessment": "documented" if selected else "unresolved",
         "basis": "See the measured constraints and supported claim ledger.", "source_refs": references},
        {"criterion": "Feasibility", "weight": 20, "assessment": "documented" if selected_rows else "unresolved",
         "basis": ("Primary measurements establish fit for the documented conditions." if selected_rows else
                   "No selected candidate has an exact primary constraint measurement."),
         "source_refs": references},
        {"criterion": "Measurable validation", "weight": 20,
         "assessment": "proposed" if research.get("experiments") else "unresolved",
         "basis": "Proposed experiments need independent execution and ground truth."},
        {"criterion": "Usability and impact", "weight": 10, "assessment": "unknown",
         "basis": "The investigation has no independent user-outcome observations."},
    ]
    return {"verdict": verdict, "recommendation": recommendation, "selected": selected,
            "alternatives": [{"candidate": candidate, "status": (
                "selected" if candidate == selected else "excluded" if candidate in verification["excluded"]
                else "provisional" if candidate in verification["provisional"] else "eligible")}
                            for candidate in verification["candidates"]],
            "dissent": [row for row, position in positions if position and position != selected],
            "unresolved_positions": [row for row, position in positions if not position],
            "uncertainties": [*research.get("issues", []), *addressed,
                *[f"{item['candidate']} {item['metric']}: {item['reason']}"
                  for item in verification.get("measurement_disputes", [])]],
            "measurement_disputes": verification.get("measurement_disputes", []),
            "selected_evidence": references, "rubric_mapping": rubric,
            "experiments": research.get("experiments", []), "version": version, "approval_required": True}
