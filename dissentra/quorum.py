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


CURRENCY_UNITS = {"USD", "EUR", "INR"}
CURRENCY_CANON = {c.casefold(): c for c in CURRENCY_UNITS}
_NUM_RE = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d{1,3})?"
_BAD_SCI_RE = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)[eE][+-]?\d{4,}"


def _convert_unit(value: Decimal, raw_unit: str, target_unit: str) -> Decimal | None:
    norm_raw = CURRENCY_CANON.get(raw_unit.casefold(), raw_unit) if raw_unit else raw_unit
    norm_dst = CURRENCY_CANON.get(target_unit.casefold(), target_unit) if target_unit else target_unit
    if norm_raw == norm_dst:
        return value
    src = UNIT_SCALES.get(norm_raw)
    dst = UNIT_SCALES.get(norm_dst)
    if not src or not dst or src[0] != dst[0]:
        return None
    return (value * src[1]) / dst[1]


def _format_decimal_str(val: Decimal) -> str:
    if val == val.to_integral_value():
        return str(val.to_integral_value())
    return format(val, "f").rstrip("0").rstrip(".")


def _parse_bounded_decimal(raw_str: str) -> tuple[Decimal | None, bool]:
    try:
        dec = Decimal(raw_str)
    except (InvalidOperation, ValueError, TypeError):
        return None, True
    if not dec.is_finite():
        return None, True
    if dec != 0 and abs(dec.adjusted()) > 12:
        return dec, True
    return dec, False


def _unit_pattern_for(target_unit: str) -> tuple[str, list[str]]:
    canon_target = CURRENCY_CANON.get(target_unit.casefold(), target_unit)
    dim = UNIT_SCALES[canon_target][0] if canon_target in UNIT_SCALES else None
    allowed = UNIT_BY_DIM[dim] if dim else [canon_target]
    if canon_target in CURRENCY_UNITS:
        # E-R5-04: ISO currency codes are case-insensitive (usd -> USD), unlike SI prefixes (mW != MW).
        alt = "|".join(f"(?i:{re.escape(u)})" for u in allowed)
    else:
        alt = "|".join(f"(?-i:{re.escape(u)})" for u in allowed)
    return alt, allowed


def _norm_header(cell: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (cell or "").casefold()).strip()


def _extract_table_measurements(source, candidate, constraint) -> list[dict]:
    """E-R5-03/E-R5-04: Extract server-derived measurements from pdfplumber tables AND plaintext pipe tables."""
    target_unit = CURRENCY_CANON.get(constraint["unit"].casefold(), constraint["unit"])
    cand_norm = normalized(candidate)
    metric_norm = normalized(constraint["metric"])
    unit_alt, allowed_units = _unit_pattern_for(target_unit)
    is_currency = target_unit in CURRENCY_UNITS
    rows_out: list[dict] = []

    def _emit_from_cells(locator: str, cells: list[str], header_cols: dict[str, list[int]], quote: str, method: str, bbox=None):
        def _cols(names):
            out = []
            for n in names:
                out.extend(header_cols.get(n, []))
            return sorted(set(out))

        c_cols = _cols(("vendor", "candidate", "option", "item", "product", "name", "unit name"))
        if not c_cols or c_cols[0] >= len(cells):
            return
        row_cand = normalized(cells[c_cols[0]])
        row_cand_stripped = re.sub(r"^vendor\s+", "", row_cand)
        if row_cand != cand_norm and row_cand_stripped != cand_norm:
            return
        m_cols = _cols(("metric", "parameter", "measure", "attribute", "property"))
        v_cols = _cols(("value", "amount", "price", "cost", "score", "reading"))
        u_cols = _cols(("currency", "unit", "units"))
        any_curr_alt = "|".join(f"(?i:{re.escape(c)})" for c in sorted(CURRENCY_UNITS))
        raw_val_str = None
        raw_unit_str = ""
        if m_cols and v_cols and m_cols[0] < len(cells) and v_cols[0] < len(cells):
            if normalized(cells[m_cols[0]]) != metric_norm:
                return
            # N02: Duplicate value columns on long-format table -> explicit ambiguity regardless of column order!
            if len(v_cols) > 1:
                vals = [cells[i].strip() for i in v_cols if i < len(cells) and cells[i].strip()]
                if len(set(vals)) > 1:
                    rows_out.append({
                        "source": source["id"], "locator": locator, "quote": quote,
                        "value": "/".join(vals), "raw_unit": cells[u_cols[0]].strip() if u_cols and u_cols[0] < len(cells) else "",
                        "out_of_range": True, "conflict_reason": "duplicate_metric_columns", "extraction_method": method, "bbox": bbox,
                    })
                    return
            raw_val_str = cells[v_cols[0]].strip()
            raw_unit_str = cells[u_cols[0]].strip() if u_cols and u_cols[0] < len(cells) else ""
        else:
            # Wide table format: Vendor | Cost | Currency  (check ALL columns matching metric name!)
            direct_cols = header_cols.get(metric_norm, [])
            if not direct_cols:
                return
            # N02: Duplicate metric headers (e.g. Vendor | Cost | Cost | Currency) -> NEVER let order pick a winner!
            if len(direct_cols) > 1:
                vals = [cells[i].strip() for i in direct_cols if i < len(cells) and cells[i].strip()]
                rows_out.append({
                    "source": source["id"], "locator": locator, "quote": quote,
                    "value": "/".join(vals) or "ambiguous",
                    "raw_unit": cells[u_cols[0]].strip() if u_cols and u_cols[0] < len(cells) else "",
                    "out_of_range": True, "conflict_reason": "duplicate_metric_columns", "extraction_method": method, "bbox": bbox,
                })
                return
            d_idx = direct_cols[0]
            if d_idx >= len(cells):
                return
            raw_val_str = cells[d_idx].strip()
            raw_unit_str = cells[u_cols[0]].strip() if u_cols and u_cols[0] < len(cells) else ""
        if not raw_val_str:
            return
        # Handle combined value+unit inside the value cell, including detecting FOREIGN currency mismatch (N03)!
        m_comb = re.fullmatch(rf"({_NUM_RE})\s*({unit_alt}|{any_curr_alt})?", raw_val_str)
        if m_comb:
            num_part = m_comb.group(1)
            inline_unit = (m_comb.group(2) or "").strip()
            # N03: Inline unit/currency vs Currency column mismatch -> explicit conflict (never silently drop!)
            if inline_unit and raw_unit_str:
                in_canon = CURRENCY_CANON.get(inline_unit.casefold(), inline_unit)
                col_canon = CURRENCY_CANON.get(raw_unit_str.casefold(), raw_unit_str)
                if in_canon != col_canon:
                    rows_out.append({
                        "source": source["id"], "locator": locator, "quote": quote,
                        "value": f"{num_part} {inline_unit} vs {col_canon}", "raw_unit": col_canon,
                        "out_of_range": True, "conflict_reason": "currency_annotation_mismatch",
                        "extraction_method": method, "bbox": bbox,
                    })
                    return
            unit_part = inline_unit or raw_unit_str
        else:
            m_bad = re.fullmatch(rf"({_BAD_SCI_RE})\s*({unit_alt})?", raw_val_str)
            if m_bad:
                rows_out.append({
                    "source": source["id"], "locator": locator, "quote": quote,
                    "value": m_bad.group(1), "raw_unit": m_bad.group(2) or raw_unit_str,
                    "out_of_range": True, "extraction_method": method, "bbox": bbox,
                })
            return
        if not unit_part:
            return
        canon_unit = CURRENCY_CANON.get(unit_part.casefold(), unit_part) if (is_currency or unit_part.casefold() in CURRENCY_CANON) else unit_part
        # N03: Foreign currency on a currency constraint -> explicit incompatible conflict, NOT silently ignored!
        if is_currency and canon_unit in CURRENCY_UNITS and canon_unit != target_unit:
            rows_out.append({
                "source": source["id"], "locator": locator, "quote": quote,
                "value": num_part, "raw_unit": canon_unit,
                "out_of_range": True, "conflict_reason": "incompatible_currency",
                "extraction_method": method, "bbox": bbox,
            })
            return
        if canon_unit not in allowed_units:
            return
        raw_val, oor = _parse_bounded_decimal(num_part)
        if oor or raw_val is None:
            rows_out.append({
                "source": source["id"], "locator": locator, "quote": quote,
                "value": num_part, "raw_unit": unit_part, "out_of_range": True,
                "extraction_method": method, "bbox": bbox,
            })
            return
        converted = _convert_unit(raw_val, canon_unit, target_unit)
        if converted is None or not converted.is_finite():
            rows_out.append({
                "source": source["id"], "locator": locator, "quote": quote,
                "value": str(raw_val), "raw_unit": unit_part, "out_of_range": True,
                "extraction_method": method, "bbox": bbox,
            })
            return
        val_str = _format_decimal_str(converted)
        rows_out.append({
            "source": source["id"], "locator": locator, "quote": quote,
            "value": val_str, "raw_value": str(raw_val), "raw_unit": canon_unit, "unit": target_unit,
            "out_of_range": False, "extraction_method": method, "bbox": bbox,
        })

    def _build_header_cols(cells: list[str]) -> dict[str, list[int]]:
        hc: dict[str, list[int]] = {}
        for idx, h in enumerate(cells):
            nh = _norm_header(h)
            if nh:
                hc.setdefault(nh, []).append(idx)
        return hc

    # 1. Server-extracted pdfplumber tables (first-class evidence!)
    for tbl in source.get("pdf_tables") or []:
        trows = tbl.get("rows") or []
        if len(trows) < 2:
            continue
        header_cells = trows[0].get("cells") or []
        header_cols = _build_header_cols(header_cells)
        if not header_cols:
            continue
        page_num = tbl.get("page", 1)
        t_idx = int(tbl.get("table_index", 0)) + 1
        bbox = tbl.get("bbox")
        for trow in trows[1:]:
            cells = trow.get("cells") or []
            r_idx = int(trow.get("row_index", 0)) + 1
            loc = f"P{page_num}:T{t_idx}:R{r_idx}"
            quote = " | ".join(cells)
            _emit_from_cells(loc, cells, header_cols, quote, "pdf_table", bbox=bbox)

    # 2. Plaintext pipe-separated tables inside passages
    passages = source.get("passages") or []
    header_cols: dict[str, list[int]] | None = None
    for passage in passages:
        line = passage["excerpt"].strip()
        if "|" not in line:
            header_cols = None
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or all(re.fullmatch(r"[-:\s]+", c) for c in cells):
            continue
        norm_cells = [_norm_header(c) for c in cells]
        if header_cols is None and any(h in {"vendor", "candidate", "option", "item", "name"} for h in norm_cells):
            header_cols = _build_header_cols(cells)
            continue
        if header_cols is not None:
            _emit_from_cells(passage["locator"], cells, header_cols, passage["excerpt"], "text_table")
    return rows_out


def measurement_rows(sources, candidate, constraint, kind="primary"):
    """Exact case-sensitive SI unit matching, case-insensitive ISO currency, bounded scientific notation, prose & tables."""
    cand_tokens = r"\s+".join(re.escape(token) for token in candidate.split())
    metric_tokens = r"\s+".join(re.escape(token) for token in constraint["metric"].split())
    target_unit = CURRENCY_CANON.get(constraint["unit"].casefold(), constraint["unit"])
    unit_alt, allowed_units = _unit_pattern_for(target_unit)
    is_currency = target_unit in CURRENCY_UNITS
    end = r"\s*[.]?\s*$" if kind == "primary" else r"\s*(?:$|\.)"
    # 1. Canonical "A cost: 80 USD." / "A cost = 2.00e2 usd."
    canonical_re = re.compile(
        rf"^\s*(?i:{cand_tokens}\s+{metric_tokens})\s*[:=]\s*(?P<value>{_NUM_RE})\s*(?P<unit>{unit_alt}){end}"
    )
    # 2. Natural-language prose: "Vendor A's cost is 40 USD." / "A cost is 40 USD."
    prose_re = re.compile(
        rf"^\s*(?i:(?:vendor\s+)?{cand_tokens}(?:'s|\u2019s)?\s+{metric_tokens}\s+(?:is|was|equals)\s+)(?P<value>{_NUM_RE})\s*(?P<unit>{unit_alt}){end}"
    )
    # 3. Extreme scientific notation (e.g., 1e99999) so it is surfaced as out_of_range, never silently dropped!
    bad_sci_re = re.compile(
        rf"^\s*(?i:(?:vendor\s+)?{cand_tokens}(?:'s|\u2019s)?\s+{metric_tokens}\s*(?:[:=]|is|was)\s*)(?P<value>{_BAD_SCI_RE})\s*(?P<unit>{unit_alt}){end}"
    )
    # 4. N03: Detect foreign currency on same candidate+metric (e.g. primary 80 USD + primary 150 EUR)!
    other_currencies = sorted(c for c in CURRENCY_UNITS if c != target_unit)
    foreign_curr_re = (
        re.compile(
            rf"^\s*(?i:(?:vendor\s+)?{cand_tokens}(?:'s|\u2019s)?\s+{metric_tokens}\s*(?:[:=]|is|was)\s*)(?P<value>{_NUM_RE})\s*(?P<unit>(?i:{'|'.join(other_currencies)})){end}"
        )
        if is_currency and other_currencies else None
    )
    rows = []
    for source in sources:
        if source["access"] != "full" or source.get("kind") != kind:
            continue
        for passage in source["passages"]:
            match = canonical_re.match(passage["excerpt"]) or prose_re.match(passage["excerpt"])
            if not match:
                bad_match = bad_sci_re.match(passage["excerpt"])
                if bad_match:
                    rows.append({
                        "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                        "value": bad_match.group("value"), "raw_unit": bad_match.group("unit"), "out_of_range": True,
                    })
                    continue
                if foreign_curr_re:
                    fm = foreign_curr_re.match(passage["excerpt"])
                    if fm:
                        rows.append({
                            "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                            "value": fm.group("value"),
                            "raw_unit": CURRENCY_CANON.get(fm.group("unit").casefold(), fm.group("unit")),
                            "out_of_range": True,
                            "conflict_reason": "incompatible_currency",
                        })
                continue
            raw_val_str = match.group("value")
            raw_unit_raw = match.group("unit")
            raw_unit = CURRENCY_CANON.get(raw_unit_raw.casefold(), raw_unit_raw) if is_currency else raw_unit_raw
            if raw_unit not in allowed_units:
                continue
            raw_val, oor = _parse_bounded_decimal(raw_val_str)
            if oor or raw_val is None:
                rows.append({
                    "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                    "value": str(raw_val) if raw_val is not None else raw_val_str,
                    "raw_unit": raw_unit_raw, "out_of_range": True,
                })
                continue
            converted = _convert_unit(raw_val, raw_unit, target_unit)
            if converted is None or not converted.is_finite():
                rows.append({
                    "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                    "value": str(raw_val), "raw_unit": raw_unit_raw, "out_of_range": True,
                })
                continue
            val_str = _format_decimal_str(converted)
            rows.append({
                "source": source["id"], "locator": passage["locator"], "quote": passage["excerpt"],
                "value": val_str, "raw_value": str(raw_val), "raw_unit": raw_unit, "unit": target_unit,
                "out_of_range": False,
            })
        # Also collect server-derived PDF table & plaintext pipe-table rows!
        rows.extend(_extract_table_measurements(source, candidate, constraint))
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
    return {**result, "status": "pass" if check else "fail", "value": _format_decimal_str(value), "source": rows[0]["source"],
            "reason": f"Measured {_format_decimal_str(value)} {constraint['unit']} against {constraint['op']} {limit}."}


def audit_comparability(structured_evidence, sources=(), constraints=()):
    """E03/E-R5-08: Server-side comparability checks across mixed AND materially unknown conditions."""
    issues = []
    if structured_evidence:
        by_metric = {}
        for row in structured_evidence:
            metric = normalized(row.get("metric") or "")
            if not metric:
                continue
            by_metric.setdefault(metric, []).append(row)
        checks = (
            ("currency", lambda r: (r.get("currency") or "").strip().upper(), {""}, {""}, "Mixed or missing currency basis."),
            ("tax_basis", lambda r: (r.get("tax_basis") or "unknown").strip().lower(), {"", "unknown"}, {"not_applicable"}, "Mixed or unknown tax inclusion basis."),
            ("period", lambda r: (r.get("period") or "unknown").strip().lower(), {"", "unknown"}, {"not_applicable"}, "Mixed or unknown billing/rate periods."),
            ("quantity_basis", lambda r: (r.get("quantity_basis") or "unknown").strip().lower(), {"", "unknown"}, {"not_applicable"}, "Mixed or unknown quantity or package sizes."),
            ("test_scope", lambda r: (r.get("test_scope") or "unspecified").strip().lower(), {"", "unspecified", "unknown"}, {"not_applicable"}, "Mixed or unspecified test scopes."),
            ("test_conditions", lambda r: normalized(r.get("test_conditions") or ""), {""}, {"not_applicable"}, "Differing test conditions across readings."),
        )
        for metric, rows in by_metric.items():
            for field, getter, unknown_vals, na_vals, msg in checks:
                known = sorted({getter(r) for r in rows if getter(r) not in (unknown_vals | na_vals)})
                has_unknown = any(getter(r) in unknown_vals for r in rows)
                if len(known) > 1:
                    issues.append({
                        "metric": metric,
                        "field": field,
                        "values": known,
                        "status": "incompatible",
                        "reason": msg,
                        "row_ids": [r.get("row_id") for r in rows if r.get("row_id")],
                    })
                elif len(known) == 1 and has_unknown:
                    issues.append({
                        "metric": metric,
                        "field": field,
                        "values": [*known, "unknown"],
                        "status": "incomplete_basis",
                        "reason": f"Material {field} is unknown on one or more rows compared against '{known[0]}'.",
                        "row_ids": [r.get("row_id") for r in rows if r.get("row_id")],
                    })
    # N06: Normalize billing period abbreviations (/mo, /yr, /hr) and scope prose detection to metric/price lines ONLY!
    _period_patterns = (
        ("monthly", r"(?:\bmonthly\b|\bper\s+month\b|/mo\b)"),
        ("annual", r"(?:\bannual(?:ly)?\b|\byearly\b|\bper\s+year\b|/yr\b)"),
        ("hourly", r"(?:\bhourly\b|\bper\s+hour\b|/hr\b)"),
        ("one_time", r"(?:\bone[- ]time\b)"),
    )
    scoped_lines = []
    metric_terms = {normalized(c.get("metric") or "") for c in (constraints or ()) if c.get("metric")}
    price_terms = metric_terms | {"price", "cost", "fee", "rate", "cap", "budget", "billing", "subscription"}
    for s in (sources or ()):
        if s.get("access") != "full" or s.get("kind") != "primary":
            continue
        for line in (s.get("text") or "").splitlines():
            low = line.casefold()
            # Ignore unrelated prose (e.g. "Annual staff training is included.")!
            if any(term in low for term in price_terms):
                scoped_lines.append(low)
    scoped_text = "\n".join(scoped_lines)
    if scoped_text:
        found_periods = sorted({
            label for label, pat in _period_patterns if re.search(pat, scoped_text)
        })
        if len(found_periods) > 1:
            for c_spec in (constraints or ()):
                m = normalized(c_spec.get("metric") or "")
                u = (c_spec.get("unit") or "").upper()
                if m and (u in CURRENCY_UNITS or "cost" in m or "price" in m):
                    if not any(i["metric"] == m and i["field"] == "period" for i in issues):
                        issues.append({
                            "metric": m,
                            "field": "period",
                            "values": found_periods,
                            "status": "incomplete_basis",
                            "reason": "Scoped price/metric text mixes multiple billing periods without typed constraint basis.",
                            "row_ids": [],
                        })
    return issues


def _valid_table_locators(src: dict) -> dict[str, str]:
    locs: dict[str, str] = {}
    for tbl in src.get("pdf_tables") or []:
        page = tbl.get("page", 1)
        t_idx = int(tbl.get("table_index", 0)) + 1
        for trow in tbl.get("rows") or []:
            r_idx = int(trow.get("row_index", 0)) + 1
            cells = trow.get("cells") or []
            locs[f"P{page}:T{t_idx}:R{r_idx}"] = " | ".join(cells)
    return locs


def reconcile_structured_rows(sources, structured_evidence, candidates, constraints):
    """E02/E-R5-06: Strict server-authoritative reconciliation & quarantine of StructuredRow records."""
    source_map = {s["id"]: s for s in sources}
    known_cands = {normalized(c): c for c in candidates}
    row_id_counts = {}
    for r in structured_evidence or []:
        rid = str(r.get("row_id") or "").strip()
        if rid:
            row_id_counts[rid] = row_id_counts.get(rid, 0) + 1
    reconciled = []
    conflicts = []
    for row in structured_evidence or []:
        errors: list[str] = []
        rid = str(row.get("row_id") or "").strip()
        if row_id_counts.get(rid, 0) > 1:
            errors.append("duplicate_row_id")
        sid = row.get("source_id") or ""
        src = source_map.get(sid)
        if not src or src.get("access") != "full":
            errors.append("unknown_source")
        raw_val = str(row.get("raw_value") or "").strip()
        orig_val = str(row.get("original_value") or raw_val).strip()
        unit = str(row.get("raw_unit") or "").strip()
        method = row.get("extraction_method") or "manual"
        cand_norm = known_cands.get(normalized(row.get("candidate") or ""))
        if not cand_norm:
            errors.append("unknown_candidate")
        edited = bool(orig_val and raw_val and orig_val != raw_val)
        quote = (row.get("quote") or "").strip()
        locator = (row.get("locator") or "").strip()
        confirmed = bool(row.get("confirmed"))
        # Strict locator + quote-at-locator verification (not substring anywhere in document!)
        locator_verified = False
        quote_verified = False
        matched_text = ""
        if src and src.get("access") == "full":
            passage_map = {p["locator"]: p["excerpt"] for p in src.get("passages") or []}
            table_map = _valid_table_locators(src)
            if locator:
                if locator in passage_map:
                    locator_verified = True
                    matched_text = passage_map[locator]
                elif locator in table_map:
                    locator_verified = True
                    matched_text = table_map[locator]
                else:
                    errors.append("invalid_locator")
                if locator_verified and quote and (quote == matched_text or quote in matched_text):
                    quote_verified = True
                elif quote:
                    errors.append("quote_not_at_locator")
            elif quote:
                # Without locator, exact text/table match checks quote presence, NOT locator verification
                if quote in (src.get("text") or "") or any(quote == t or quote in t for t in table_map.values()):
                    quote_verified = True
        # Strict bounded Decimal parse (never coerce malformed or overflow number!)
        parsed_dec, malformed = _parse_bounded_decimal(raw_val) if raw_val else (None, True)
        if malformed:
            errors.append("malformed_numeric")
        # Validate unit case strictly for SI units (allow uppercase/lowercase ISO currency)
        if unit and unit not in UNIT_SCALES and unit.casefold() not in CURRENCY_CANON:
            errors.append("unknown_unit")
        elif unit and unit.casefold() in CURRENCY_CANON and unit != unit.upper():
            errors.append("noncanonical_currency_case")
        # N05: Semantic binding — quote must actually mention candidate, metric, unit/currency, AND numeric value!
        quote_value_matches = True
        if quote_verified and not edited and matched_text:
            low_match = matched_text.casefold()
            nums_in_quote = re.findall(_NUM_RE, matched_text)
            if not nums_in_quote:
                quote_value_matches = False
                errors.append("quote_missing_value")
            elif parsed_dec is not None:
                parsed_quote_nums = []
                for nstr in nums_in_quote:
                    d_q, bad_q = _parse_bounded_decimal(nstr)
                    if not bad_q and d_q is not None:
                        parsed_quote_nums.append(d_q)
                if parsed_quote_nums and all(d_q != parsed_dec for d_q in parsed_quote_nums):
                    quote_value_matches = False
                    errors.append("quote_value_mismatch")
            if cand_norm and cand_norm.casefold() not in low_match:
                quote_value_matches = False
                errors.append("quote_candidate_mismatch")
            row_metric_low = normalized(row.get("metric") or "")
            if row_metric_low and row_metric_low not in normalized(matched_text):
                quote_value_matches = False
                errors.append("quote_metric_mismatch")
            if unit:
                if unit.casefold() in CURRENCY_CANON:
                    if unit.casefold() not in low_match:
                        quote_value_matches = False
                        errors.append("quote_unit_mismatch")
                elif unit not in matched_text:
                    quote_value_matches = False
                    errors.append("quote_unit_mismatch")
        # A forged/unlinked/unconfirmed-invalid row is quarantined so it cannot masquerade as proof OR DoS valid primary text
        quarantined = bool(
            "unknown_source" in errors
            or "duplicate_row_id" in errors
            or "malformed_numeric" in errors
            or ("invalid_locator" in errors and not confirmed)
            or ("quote_not_at_locator" in errors)
        )
        independently_verified = bool(
            src
            and src.get("kind") == "primary"
            and confirmed
            and locator_verified
            and quote_verified
            and quote_value_matches
            and not edited
            and method != "manual"
            and not malformed
            and not errors
        )
        # Check for conflict against exact original primary passage for matching candidate & metric
        # ONLY propagate conflicts from non-quarantined, source-bound rows (prevents forged DoS while catching real edits!)
        text_conflict = False
        if not quarantined and src and src.get("access") == "full" and quote_verified:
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
                                        "row_id": rid,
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
            "row_id": rid,
            "candidate": cand_norm or row.get("candidate"),
            "metric": row.get("metric"),
            "raw_value": raw_val,
            "original_value": orig_val,
            "normalized_decimal": str(parsed_dec) if parsed_dec is not None and not malformed else None,
            "unit": unit,
            "source_id": sid,
            "locator": locator,
            "extraction_method": method,
            "confirmed": confirmed,
            "edited": edited,
            "locator_verified": locator_verified,
            "quote_verified": quote_verified,
            "independently_verified": independently_verified,
            "quarantined": quarantined,
            "errors": errors,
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
    structured_ledger, structured_conflicts = reconcile_structured_rows(sources, structured_evidence, candidates, constraints)
    # N07: Exclude quarantined rows (e.g. unknown source S9, duplicate ID, malformed) from comparability checks!
    quarantined_ids = {r["row_id"] for r in structured_ledger if r.get("quarantined")}
    admitted_structured = [
        r for r in (structured_evidence or ())
        if str(r.get("row_id") or "").strip() not in quarantined_ids
    ]
    comparability_issues = audit_comparability(admitted_structured, sources=sources, constraints=constraints)
    # Detect unresolved disputes BEFORE building final eligibility so conflicts NEVER pass silently (E-R5-04)!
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
    # E02/E03/E-R5-04: propagate comparability issues, text-vs-table conflicts, and report disputes to 'unknown'!
    incompat_metrics = {item["metric"] for item in comparability_issues}
    conflict_pairs = {(c["candidate"], normalized(c["metric"])) for c in structured_conflicts}
    dispute_pairs = {(d["candidate"], normalized(d["metric"])) for d in disputes}
    updated_matrix = []
    for row in matrix:
        if (row["candidate"], normalized(row["metric"])) in dispute_pairs and row["status"] != "fail":
            updated_matrix.append({
                **row,
                "status": "unknown",
                "reason": "Published report value contradicts primary measurement; scope adjudication required.",
            })
        elif normalized(row["metric"]) in incompat_metrics:
            updated_matrix.append({
                **row,
                "status": "unknown",
                "reason": "Incompatible or incomplete comparability conditions (currency, tax, period, or test scope).",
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


def _vote_group_key(row: dict, identity_by_seat: dict | None) -> str:
    """E-R5-09: Conservative effective-model / family grouping; unknown seats collapse into one shared bucket."""
    seat = row.get("seat")
    info = (identity_by_seat or {}).get(seat, {}) if seat else {}
    fam = (row.get("family") or info.get("family") or "").strip().lower()
    mod = (row.get("model") or info.get("model") or "").strip().lower()
    if fam and fam != "unknown":
        return f"family:{fam}"
    if mod and mod != "unknown":
        return f"model:{mod}"
    # Preserve deterministic single-seat callers that pass no identity metadata at all (e.g., unit rules)
    if not seat and not identity_by_seat:
        return "deterministic:single"
    return "unknown_shared_group"


def decide(verification, revisions, research, version, *, independence=None):
    eligible = verification["eligible"]
    unresolved = [claim for claim in verification["claims"] if claim["material"] and claim["status"] != "supported"]
    known = {normalized(candidate): candidate for candidate in verification["candidates"]}
    positions = [(row, known.get(normalized(row.get("position") or ""))) for row in revisions]
    raw_counts = {candidate: sum(position == candidate for _, position in positions) for candidate in eligible}
    # E-R5-09: Group decisive votes by conservative effective model/family so duplicates cannot outvote distinct families!
    identity_by_seat = {
        s["seat"]: s for s in (independence or {}).get("seats", []) if s.get("seat")
    } if isinstance(independence, dict) else None
    grouped: dict[str, list[str | None]] = {}
    for row, pos in positions:
        gkey = _vote_group_key(row, identity_by_seat)
        grouped.setdefault(gkey, []).append(pos)
    dedup_counts = {candidate: 0 for candidate in eligible}
    group_outcomes = {}
    for gkey, gpos in grouped.items():
        distinct = {p for p in gpos if p in eligible}
        if len(distinct) == 1 and len({p for p in gpos}) == 1:
            choice = next(iter(distinct))
            dedup_counts[choice] += 1
            group_outcomes[gkey] = choice
        else:
            group_outcomes[gkey] = "abstain_split"
    top = max(dedup_counts.values(), default=0)
    if top > 0:
        favored = [candidate for candidate in eligible if dedup_counts[candidate] == top]
    elif len(eligible) == 1:
        # Preserve single-eligible candidate when all seats voted for excluded/ineligible candidates or abstained.
        favored = list(eligible)
    else:
        favored = []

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
            "vote_tally_raw": raw_counts,
            "vote_tally_independent": dedup_counts,
            "deduplicated_votes": group_outcomes,
            "selected_evidence": references, "rubric_mapping": rubric,
            "experiments": research.get("experiments", []), "version": version, "approval_required": True}
