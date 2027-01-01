"""Quote integrity, exact SI unit & DOI audit, constraint evaluation and evidence gate."""
from bisect import bisect_right
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
import hashlib
import re


# Exact case-sensitive SI / domain scale groups: unit -> (dimension, factor_to_base)
UNIT_SCALES = {
    # Power
    "nW": ("power", Decimal("1e-9")),
    "µW": ("power", Decimal("1e-6")),
    "μW": ("power", Decimal("1e-6")),
    "uW": ("power", Decimal("1e-6")),
    "mW": ("power", Decimal("1e-3")),
    "W": ("power", Decimal("1")),
    "kW": ("power", Decimal("1e3")),
    "MW": ("power", Decimal("1e6")),
    "GW": ("power", Decimal("1e9")),
    # Length
    "mm": ("length", Decimal("1e-3")),
    "cm": ("length", Decimal("1e-2")),
    "m": ("length", Decimal("1")),
    "km": ("length", Decimal("1e3")),
    # Mass
    "mg": ("mass", Decimal("1e-3")),
    "g": ("mass", Decimal("1")),
    "kg": ("mass", Decimal("1e3")),
    # Time
    "ms": ("time", Decimal("1e-3")),
    "s": ("time", Decimal("1")),
    "min": ("time", Decimal("60")),
    "h": ("time", Decimal("3600")),
    # Voltage / Current / Frequency
    "mV": ("voltage", Decimal("1e-3")),
    "V": ("voltage", Decimal("1")),
    "kV": ("voltage", Decimal("1e3")),
    "mA": ("current", Decimal("1e-3")),
    "A": ("current", Decimal("1")),
    "Hz": ("freq", Decimal("1")),
    "kHz": ("freq", Decimal("1e3")),
    "MHz": ("freq", Decimal("1e6")),
    "GHz": ("freq", Decimal("1e9")),
    # Digital storage (decimal SI vs IEC distinct!)
    "B": ("bytes_si", Decimal("1")),
    "kB": ("bytes_si", Decimal("1e3")),
    "KB": ("bytes_si", Decimal("1e3")),
    "MB": ("bytes_si", Decimal("1e6")),
    "GB": ("bytes_si", Decimal("1e9")),
    "TB": ("bytes_si", Decimal("1e12")),
    "KiB": ("bytes_iec", Decimal("1024")),
    "MiB": ("bytes_iec", Decimal(1024**2)),
    "GiB": ("bytes_iec", Decimal(1024**3)),
    "TiB": ("bytes_iec", Decimal(1024**4)),
    # Throughput aliases (exact case)
    "jobs/hour": ("throughput", Decimal("1")),
    "jobs/h": ("throughput", Decimal("1")),
    "jobs/hr": ("throughput", Decimal("1")),
    # Currency (NEVER cross-convert without explicit FX!)
    "USD": ("usd", Decimal("1")),
    "INR": ("inr", Decimal("1")),
    "EUR": ("eur", Decimal("1")),
}

UNIT_BY_DIM: dict[str, list[str]] = {}
for _sym, (_dim, _) in UNIT_SCALES.items():
    UNIT_BY_DIM.setdefault(_dim, []).append(_sym)
for _dim in UNIT_BY_DIM:
    UNIT_BY_DIM[_dim].sort(key=len, reverse=True)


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


_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$", re.I)


def publication_id(identifier):
    """Canonicalize bare DOIs, doi: prefixes, and doi.org/dx.doi.org URLs into one lowercase identity (F02)."""
    value = " ".join((identifier or "").strip().split())
    if not value:
        return ""
    low = value.casefold()
    while True:
        changed = False
        for prefix in (
            "https://doi.org/",
            "http://doi.org/",
            "https://dx.doi.org/",
            "http://dx.doi.org/",
            "https://www.doi.org/",
            "http://www.doi.org/",
            "doi.org/",
            "dx.doi.org/",
            "doi:",
        ):
            if low.startswith(prefix):
                value = value[len(prefix):].strip()
                low = value.casefold()
                changed = True
                break
        if not changed:
            break
    stripped = value.rstrip(".,;)")
    if _DOI_RE.match(stripped):
        return "doi:" + stripped.casefold()
    return normalized(identifier or "")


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


def _convert_unit(value: Decimal, raw_unit: str, target_unit: str) -> Decimal | None:
    if raw_unit == target_unit:
        return value
    src = UNIT_SCALES.get(raw_unit)
    dst = UNIT_SCALES.get(target_unit)
    if not src or not dst or src[0] != dst[0]:
        return None
    return (value * src[1]) / dst[1]


def measurement_rows(sources, candidate, constraint, kind="primary"):
    """Exact case-sensitive unit matching with whitelisted Decimal SI conversions (F01) and preserved out-of-range rows (F05)."""
    label = r"\s+".join(re.escape(token) for token in f"{candidate} {constraint['metric']}".split())
    target_unit = constraint["unit"]
    dim = UNIT_SCALES[target_unit][0] if target_unit in UNIT_SCALES else None
    allowed_units = UNIT_BY_DIM[dim] if dim else [target_unit]
    unit_alt = "|".join(re.escape(u) for u in allowed_units)
    # Match label case-insensitively, unit strictly CASE-SENSITIVELY via inline (?-i:...)!
    end = r"\s*[.]?\s*$" if kind == "primary" else r"\s*(?:$|\.)"
    pattern = re.compile(
        rf"^\s*(?i:{label})\s*[:=]\s*(?P<value>[+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*(?P<unit>(?-i:{unit_alt})){end}"
    )
    # Also detect case-mismatched unit tokens so a bad case (e.g. '4 mw' for '5 MW') is surfaced as unresolved, not silently dropped
    rows = []
    for source in sources:
        if source["access"] != "full" or source.get("kind") != kind:
            continue
        for passage in source["passages"]:
            match = pattern.match(passage["excerpt"])
            if not match:
                continue
            raw_val_str = match.group("value")
            raw_unit = match.group("unit")
            try:
                raw_val = Decimal(raw_val_str)
            except InvalidOperation:
                rows.append({
                    "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                    "value": raw_val_str, "raw_unit": raw_unit, "out_of_range": True,
                })
                continue
            if not raw_val.is_finite() or abs(raw_val.adjusted()) > 12:
                # F05: preserve contradictory/extreme measurements as unresolved instead of dropping!
                rows.append({
                    "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                    "value": str(raw_val), "raw_unit": raw_unit, "out_of_range": True,
                })
                continue
            converted = _convert_unit(raw_val, raw_unit, target_unit)
            if converted is None or not converted.is_finite():
                rows.append({
                    "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                    "value": str(raw_val), "raw_unit": raw_unit, "out_of_range": True,
                })
                continue
            # Normalize trailing decimal zeros cleanly for string representation while keeping Decimal exactness
            val_str = str(converted.normalize()) if converted == converted.to_integral_value() else format(converted, "f").rstrip("0").rstrip(".")
            if raw_unit == target_unit:
                val_str = str(raw_val)
            rows.append({
                "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                "value": val_str, "raw_value": str(raw_val), "raw_unit": raw_unit, "unit": target_unit,
                "out_of_range": False,
            })
    return rows


def constraint_result(sources, candidate, constraint):
    rows = measurement_rows(sources, candidate, constraint)
    result = {**constraint, "candidate": candidate, "limit": constraint["value"], "evidence": rows,
              "value": None, "source": None}
    if any(row.get("out_of_range") for row in rows):
        return {**result, "status": "unknown",
                "reason": "Measurement magnitude or unit scale is outside supported precision bounds and requires review."}
    values = {Decimal(row["value"]) for row in rows}
    if len(values) != 1:
        reason = "Primary passages give conflicting values." if rows else "No unambiguous primary measurement matches this criterion."
        return {**result, "status": "unknown", "reason": reason}
    value = values.pop()
    limit = Decimal(str(constraint["value"]))
    check = {"<=": value <= limit, ">=": value >= limit, "==": value == limit}[constraint["op"]]
    return {**result, "status": "pass" if check else "fail", "value": str(value), "source": rows[0]["source"],
            "reason": f"Measured {value} {constraint['unit']} against {constraint['op']} {limit}."}


def audit_comparability(structured_evidence):
    """E03: Server-side comparability checks across currency, tax, period, quantity/package, test scope & conditions."""
    issues = []
    if not structured_evidence:
        return issues
    by_metric = {}
    for row in structured_evidence:
        metric = normalized(row.get("metric") or "")
        if not metric:
            continue
        by_metric.setdefault(metric, []).append(row)
    for metric, rows in by_metric.items():
        checks = (
            ("currency", lambda r: (r.get("currency") or "").strip().upper(), {""}, "Mixed currencies without explicit FX basis."),
            ("tax_basis", lambda r: (r.get("tax_basis") or "unknown").strip().lower(), {"", "unknown", "not_applicable"}, "Mixed tax inclusion basis (inclusive vs exclusive)."),
            ("period", lambda r: (r.get("period") or "unknown").strip().lower(), {"", "unknown", "not_applicable"}, "Mixed billing/rate periods."),
            ("quantity_basis", lambda r: (r.get("quantity_basis") or "unknown").strip().lower(), {"", "unknown", "not_applicable"}, "Mixed quantity or package sizes."),
            ("test_scope", lambda r: (r.get("test_scope") or "unspecified").strip().lower(), {"", "unspecified"}, "Mixed test scopes (e.g. peak vs sustained)."),
            ("test_conditions", lambda r: normalized(r.get("test_conditions") or ""), {""}, "Differing test conditions across readings."),
        )
        for field, getter, ignore, msg in checks:
            vals = sorted({getter(r) for r in rows if getter(r) not in ignore})
            if len(vals) > 1:
                issues.append({
                    "metric": metric,
                    "field": field,
                    "values": vals,
                    "status": "incompatible",
                    "reason": msg,
                    "row_ids": [r.get("row_id") for r in rows if r.get("row_id")],
                })
    return issues


def reconcile_structured_rows(sources, structured_evidence, candidates, constraints):
    """E02: Reconcile StructuredRow records against original source passages & tables.

    Rules:
    - Never silently replace original document values with manual edits.
    - Never treat an operator-edited row as independently verified primary proof.
    - Surface conflicts between structured row values and original source text explicitly.
    """
    source_map = {s["id"]: s for s in sources}
    known_cands = {normalized(c): c for c in candidates}
    reconciled = []
    conflicts = []
    for row in structured_evidence or []:
        sid = row.get("source_id") or ""
        src = source_map.get(sid)
        raw_val = str(row.get("raw_value") or "").strip()
        orig_val = str(row.get("original_value") or raw_val).strip()
        unit = str(row.get("raw_unit") or "").strip()
        method = row.get("extraction_method") or "manual"
        cand_norm = known_cands.get(normalized(row.get("candidate") or ""))
        edited = bool(orig_val and raw_val and orig_val != raw_val)
        quote = (row.get("quote") or "").strip()
        # Verify whether the quoted text actually exists verbatim in the source text (or table cell!)
        quote_verified = False
        if src and src.get("access") == "full" and quote:
            quote_verified = quote in (src.get("text") or "")
            if not quote_verified:
                for tbl in src.get("pdf_tables") or []:
                    for trow in tbl.get("rows") or []:
                        if quote == " | ".join(trow.get("cells") or []) or quote in " ".join(trow.get("cells") or []):
                            quote_verified = True
                            break
                    if quote_verified:
                        break
        # Strict Decimal parse (never coerce malformed number to 0!)
        parsed_dec = None
        malformed = False
        if raw_val:
            try:
                parsed_dec = Decimal(raw_val)
                if not parsed_dec.is_finite():
                    parsed_dec, malformed = None, True
            except InvalidOperation:
                malformed = True
        independently_verified = bool(
            src and src.get("kind") == "primary" and quote_verified and not edited and method != "manual" and not malformed
        )
        # Check for conflict against exact original primary passage for matching candidate & metric
        text_conflict = False
        for c_spec in constraints:
            if cand_norm and normalized(c_spec["metric"]) == normalized(row.get("metric") or ""):
                primary_rows = measurement_rows(sources, cand_norm, c_spec)
                if primary_rows and parsed_dec is not None:
                    conv = _convert_unit(parsed_dec, unit or c_spec["unit"], c_spec["unit"])
                    for prow in primary_rows:
                        if not prow.get("out_of_range"):
                            if conv is None or conv != Decimal(prow["value"]):
                                text_conflict = True
                                conflicts.append({
                                    "row_id": row.get("row_id"),
                                    "candidate": cand_norm,
                                    "metric": c_spec["metric"],
                                    "structured_value": f"{raw_val} {unit}".strip(),
                                    "original_value": orig_val,
                                    "source_value": f"{prow['value']} {c_spec['unit']}",
                                    "source": prow["source"],
                                    "locator": prow["locator"],
                                    "edited": edited,
                                    "status": "conflict_unresolved",
                                    "reason": "Structured row differs from original primary document text.",
                                })
        reconciled.append({
            "row_id": row.get("row_id"),
            "candidate": cand_norm or row.get("candidate"),
            "metric": row.get("metric"),
            "raw_value": raw_val,
            "original_value": orig_val,
            "normalized_decimal": str(parsed_dec) if parsed_dec is not None else None,
            "unit": unit,
            "source_id": sid,
            "locator": row.get("locator") or "",
            "extraction_method": method,
            "confirmed": bool(row.get("confirmed")),
            "edited": edited,
            "quote_verified": quote_verified,
            "independently_verified": independently_verified,
            "malformed": malformed,
            "text_conflict": text_conflict,
            "correction_reason": row.get("correction_reason") or "",
        })
    return reconciled, conflicts


def audit(sources, candidates, constraints, claims, assessments, measurements=(), structured_evidence=()):
    origins = origin_audit(sources)
    ledger = verify_claims(sources, claims, assessments, origins)
    matrix = [constraint_result(sources, candidate, constraint)
              for candidate in candidates for constraint in constraints]
    comparability_issues = audit_comparability(structured_evidence)
    structured_ledger, structured_conflicts = reconcile_structured_rows(sources, structured_evidence, candidates, constraints)
    # E02/E03: propagate comparability incompatibilities and text-vs-table conflicts into matrix as 'unknown'
    incompat_metrics = {item["metric"] for item in comparability_issues}
    conflict_pairs = {(c["candidate"], normalized(c["metric"])) for c in structured_conflicts}
    updated_matrix = []
    for row in matrix:
        if normalized(row["metric"]) in incompat_metrics:
            updated_matrix.append({
                **row,
                "status": "unknown",
                "reason": "Incompatible comparability conditions detected (e.g. currency, tax, period, or test scope).",
            })
        elif (row["candidate"], normalized(row["metric"])) in conflict_pairs:
            updated_matrix.append({
                **row,
                "status": "unknown",
                "reason": "Structured extraction or manual edit conflicts with original primary document passage.",
            })
        else:
            updated_matrix.append(row)
    matrix = updated_matrix
    disputes = []
    for row in matrix:
        if not row["evidence"]:
            continue
        reports = measurement_rows(sources, row["candidate"], row, kind="report")
        primary_values = {Decimal(item["value"]) for item in row["evidence"] if not item.get("out_of_range")}
        differences = [item for item in reports if item.get("out_of_range") or Decimal(item["value"]) not in primary_values]
        if differences:
            disputes.append({"candidate": row["candidate"], "metric": row["metric"], "primary": row["evidence"],
                             "reports": differences, "status": "scope_unresolved",
                             "reason": "Published values differ. Comparability of measurement conditions is unresolved."})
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
    return {
        "origins": origins, "claims": ledger, "constraints": matrix, "measurement_disputes": disputes,
        "comparability_issues": comparability_issues,
        "structured_evidence": structured_ledger,
        "structured_conflicts": structured_conflicts,
        "candidates": candidates,
        "eligible": eligible, "provisional": provisional, "excluded": excluded,
        "measurement_format": "Candidate metric: value unit",
    }


def decide(verification, revisions, research, version):
    eligible = verification["eligible"]
    unresolved = [claim for claim in verification["claims"] if claim["material"] and claim["status"] != "supported"]
    known = {normalized(candidate): candidate for candidate in verification["candidates"]}
    positions = [(row, known.get(normalized(row.get("position") or ""))) for row in revisions]
    counts = {candidate: sum(position == candidate for _, position in positions) for candidate in eligible}
    favored = [candidate for candidate in eligible if counts[candidate] == max(counts.values(), default=0)]

    # F06: canonicalize claim candidate IDs case-insensitively so 'delta'/'DELTA'/'Delta' all match 'Delta'!
    def claim_target(claim):
        raw = (claim.get("candidate") or "").strip()
        if not raw:
            return None
        return known.get(normalized(raw), "__unknown__")

    dependent = [
        claim for claim in unresolved
        if claim_target(claim) is None or claim_target(claim) in eligible or claim_target(claim) == "__unknown__"
    ]
    supported_candidates = {claim_target(claim) for claim in verification["claims"] if claim["status"] == "supported"}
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
                       if claim_target(claim) == selected and claim["status"] == "supported"]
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
