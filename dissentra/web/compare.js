import {button, empty, h, list, panel, pill} from "./views.js";

const TAX_OPTIONS = ["unknown", "exclusive", "inclusive", "not_applicable"];
const PERIOD_OPTIONS = ["unknown", "one_time", "monthly", "annual", "hourly", "not_applicable"];
const SCOPE_OPTIONS = ["unspecified", "sustained", "peak", "nominal"];

function readPdfBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result).split(",", 2)[1]));
    reader.addEventListener("error", () => reject(new Error("Could not read selected PDF.")));
    reader.readAsDataURL(file);
  });
}

function detectComparabilityWarnings(rows) {
  const warnings = [];
  const byMetric = new Map();
  for (const row of rows) {
    const k = String(row.metric || "").trim().toLowerCase();
    if (!k) continue;
    const arr = byMetric.get(k) || [];
    arr.push(row);
    byMetric.set(k, arr);
  }
  for (const [metric, group] of byMetric.entries()) {
    const taxes = new Set(group.map((r) => r.tax_basis).filter((v) => v && v !== "unknown" && v !== "not_applicable"));
    if (taxes.size > 1) warnings.push(`"${metric}": mixed tax basis (${[...taxes].join(" vs ")}). Confirm like-for-like tax treatment.`);
    const periods = new Set(group.map((r) => r.period).filter((v) => v && v !== "unknown" && v !== "not_applicable"));
    if (periods.size > 1) warnings.push(`"${metric}": mixed billing/rate period (${[...periods].join(" vs ")}).`);
    const scopes = new Set(group.map((r) => r.test_scope).filter((v) => v && v !== "unspecified"));
    if (scopes.size > 1) warnings.push(`"${metric}": mixed test scope (${[...scopes].join(" vs ")}). Peak and sustained readings are not comparable.`);
    const currs = new Set(group.map((r) => String(r.currency || "").trim().toUpperCase()).filter(Boolean));
    if (currs.size > 1) warnings.push(`"${metric}": mixed currencies (${[...currs].join(" vs ")}). Explicit FX basis required.`);
  }
  return warnings;
}

function parseRowsFromSource(source, sourceId, candidates) {
  const found = [];
  const candSet = new Set(candidates.map((c) => c.toLowerCase()));
  // 1) Extract from pdfplumber tables with real page + bbox provenance
  for (const tbl of list(source.pdf_tables)) {
    const rows = list(tbl.rows);
    for (const r of rows) {
      const cells = list(r.cells);
      if (cells.length < 3) continue;
      const cand = cells[0].trim();
      const metric = cells[1].trim();
      const valMatch = cells[2].match(/^\s*([+-]?\d+(?:\.\d+)?)\s*([^\s]*)/);
      if (!valMatch || (!candSet.size || !candSet.has(cand.toLowerCase()))) continue;
      found.push({
        row_id: `${sourceId}-T${tbl.table_index}-R${r.row_index}`,
        candidate: cand,
        metric,
        raw_value: valMatch[1],
        raw_unit: valMatch[2] || (cells[3] || "").trim(),
        currency: ["USD", "INR", "EUR"].includes((cells[3] || "").toUpperCase()) ? cells[3].toUpperCase() : "",
        tax_basis: /incl/i.test(cells.join(" ")) ? "inclusive" : /excl/i.test(cells.join(" ")) ? "exclusive" : "unknown",
        period: /month/i.test(cells.join(" ")) ? "monthly" : /annual|year/i.test(cells.join(" ")) ? "annual" : /hour|hr/i.test(cells.join(" ")) ? "hourly" : "unknown",
        test_scope: /peak/i.test(cells.join(" ")) ? "peak" : /sustain/i.test(cells.join(" ")) ? "sustained" : /nominal/i.test(cells.join(" ")) ? "nominal" : "unspecified",
        source_id: sourceId,
        locator: `P${tbl.page}:T${tbl.table_index}:R${r.row_index}`,
        quote: cells.join(" | "),
        bbox: tbl.bbox || null,
        extraction_method: "table",
        confidence: 0.92,
        confirmed: false,
        original_value: valMatch[1],
        correction_reason: "",
      });
    }
  }
  // 2) Extract from exact primary text lines
  const lines = String(source.text || "").split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    const m = line.match(/^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s+([a-zA-Z][a-zA-Z0-9 _-]{1,40}?)\s*[:=]\s*([+-]?\d+(?:\.\d+)?)\s*([A-Za-z/%µμ-]+)\.?$/);
    if (!m) continue;
    if (candSet.size && !candSet.has(m[1].trim().toLowerCase())) continue;
    const dup = found.some((f) => f.candidate.toLowerCase() === m[1].trim().toLowerCase() && f.metric.toLowerCase() === m[2].trim().toLowerCase() && f.raw_value === m[3]);
    if (dup) continue;
    found.push({
      row_id: `${sourceId}-L${i + 1}`,
      candidate: m[1].trim(),
      metric: m[2].trim(),
      raw_value: m[3],
      raw_unit: m[4].trim(),
      currency: ["USD", "INR", "EUR"].includes(m[4].trim().toUpperCase()) ? m[4].trim().toUpperCase() : "",
      tax_basis: "unknown",
      period: "unknown",
      test_scope: "unspecified",
      source_id: sourceId,
      locator: `L${i + 1}`,
      quote: line,
      bbox: null,
      extraction_method: "text",
      confidence: 0.95,
      confirmed: false,
      original_value: m[3],
      correction_reason: "",
    });
  }
  return found;
}

export function compareView({importPdf, submitRun, feedback, routes}) {
  const state = {
    title: "Lab equipment quote comparison",
    objective: "Compare vendor quotes and specification sheets against hard budget and throughput limits.",
    candidates: ["VendorA", "VendorB"],
    constraints: [
      {metric: "total cost", op: "<=", value: 1200, unit: "USD"},
      {metric: "sustained throughput", op: ">=", value: 200, unit: "jobs/hour"},
    ],
    sources: [],
    rows: [],
  };

  const container = h("div", {class: "stack"});

  const loadSample = () => {
    state.title = "Campus Lab Quote Comparison (Synthetic Demo)";
    state.objective = "Compare VendorA and VendorB lab quotes and test sheets under a 1200 USD budget and 200 jobs/hour floor.";
    state.candidates = ["VendorA", "VendorB"];
    state.constraints = [
      {metric: "total cost", op: "<=", value: 1200, unit: "USD"},
      {metric: "sustained throughput", op: ">=", value: 200, unit: "jobs/hour"},
    ];
    state.sources = [
      {
        title: "VendorA Official Spec & Quote (Synthetic)",
        kind: "primary",
        access: "full",
        identifier: "urn:synthetic:vendor-a-spec-v1",
        text: "VendorA total cost: 1120 USD.\nVendorA sustained throughput: 215 jobs/hour.\nQuote basis: exclusive of tax, one-time purchase.",
        pdf_tables: [],
      },
      {
        title: "VendorB Official Spec & Quote (Synthetic)",
        kind: "primary",
        access: "full",
        identifier: "urn:synthetic:vendor-b-spec-v1",
        text: "VendorB total cost: 1080 USD.\nVendorB sustained throughput: 185 jobs/hour.\nQuote basis: inclusive of tax, one-time purchase.",
        pdf_tables: [],
      },
    ];
    state.rows = state.sources.flatMap((s, idx) => parseRowsFromSource(s, `S${idx + 1}`, state.candidates));
    // Pre-mark comparability attributes from synthetic sample lines
    for (const r of state.rows) {
      if (r.metric === "total cost") {
        r.tax_basis = r.candidate === "VendorA" ? "exclusive" : "inclusive";
        r.period = "one_time";
      } else {
        r.test_scope = "sustained";
      }
    }
    render();
  };

  const addManualRow = () => {
    state.rows.push({
      row_id: `M${state.rows.length + 1}`,
      candidate: state.candidates[0] || "VendorA",
      metric: state.constraints[0]?.metric || "total cost",
      raw_value: "",
      raw_unit: state.constraints[0]?.unit || "USD",
      currency: "USD",
      tax_basis: "unknown",
      period: "unknown",
      test_scope: "unspecified",
      source_id: state.sources.length ? "S1" : "manual",
      locator: "manual",
      quote: "",
      bbox: null,
      extraction_method: "manual",
      confidence: 1.0,
      confirmed: false,
      original_value: "",
      correction_reason: "",
    });
    render();
  };

  const makeSelect = (opts, val, onChange, aria) => h("select", {"aria-label": aria, on: {change: (e) => onChange(e.target.value)}},
    opts.map((o) => h("option", {value: o, selected: o === val}, o)));

  const render = () => {
    const warnings = detectComparabilityWarnings(state.rows);
    const pdfStatus = h("p", {class: "small-text muted", role: "status"});
    const pdfInput = h("input", {type: "file", accept: ".pdf,application/pdf", "aria-label": "Import PDF document", on: {change: async () => {
      const file = pdfInput.files[0];
      if (!file) return;
      pdfStatus.textContent = "Extracting text layer and tables locally (no external upload)…";
      try {
        const res = await importPdf({filename: file.name, data_base64: await readPdfBase64(file)});
        const src = res.source || res;
        state.sources.push(src);
        const sid = `S${state.sources.length}`;
        const extracted = parseRowsFromSource(src, sid, state.candidates);
        state.rows.push(...extracted);
        pdfStatus.textContent = `${src.extraction_note || "PDF imported."} Found ${extracted.length} structured row(s).`;
        render();
      } catch (err) {
        pdfStatus.textContent = err.message;
      } finally {
        pdfInput.value = "";
      }
    }}});

    const submitDeterministic = (ctrl) => {
      if (!state.sources.length) {
        feedback("Import at least one document or load the synthetic sample first.");
        return;
      }
      // Freeze confirmed manual edits cleanly as an attributed amendment note WITHOUT mutating raw originals.
      const confirmedRows = state.rows.filter((r) => r.confirmed && r.candidate && r.metric && r.raw_value);
      const sources = state.sources.map((s) => ({
        title: s.title, text: s.text, kind: s.kind || "primary",
        identifier: s.identifier || "", origin: s.origin || "", origin_basis: s.origin_basis || "",
        access: s.access || "full", document_sha256: s.document_sha256 || "",
        pdf_page_starts: s.pdf_page_starts || [], pdf_tables: s.pdf_tables || [],
        extraction_note: s.extraction_note || "",
      }));
      const corrected = confirmedRows.filter((r) => r.original_value && r.raw_value !== r.original_value);
      if (corrected.length) {
        const lines = corrected.map((r) => `${r.candidate} ${r.metric}: ${r.raw_value} ${r.raw_unit} [corrected from ${r.original_value}: ${r.correction_reason || "manual review"}]`);
        sources.push({title: "Confirmed operator corrections", text: lines.join("\n"), kind: "other", access: "full"});
      }
      const seat = routes.find((r) => r.cost_status === "free")?.id || "nim_2";
      submitRun({
        title: state.title,
        objective: state.objective,
        candidates: state.candidates.filter(Boolean),
        constraints: state.constraints.map((c) => ({...c, value: Number(c.value)})),
        sources,
        structured_evidence: state.rows.filter((r) => r.candidate && r.metric && r.raw_value).map((r) => ({
          ...r,
          confidence: r.confidence ?? null,
          bbox: Array.isArray(r.bbox) && r.bbox.length === 4 ? r.bbox : null,
        })),
        mode: "adaptive",
        seats: [seat],
        consent: false,
        max_calls: 1,
        max_seconds: 120,
        max_tokens: 512,
        max_total_tokens: 10000,
        spend_cap_credits: 0,
        allow_unknown_cost: false,
        synthetic: state.title.toLowerCase().includes("synthetic"),
      }, ctrl);
    };

    container.replaceChildren(
      h("header", {class: "page-head"},
        h("span", {class: "welcome-label"}, "Local document workflow · Zero keys required"),
        h("h1", {}, "Compare documents"),
        h("p", {}, "Import digital PDFs locally (pypdf + pdfplumber tables & bounding boxes), verify extracted rows and comparability conditions, and evaluate deterministically before calling any model."),
        h("div", {class: "row"},
          button("Load synthetic lab sample", loadSample, "primary"),
          h("a", {class: "button", href: "#/replay/evidence"}, "Try recorded case"))),

      panel(
        h("h2", {}, "Step A · Requirements & candidates"),
        h("div", {class: "columns"},
          h("label", {}, "Investigation title", h("input", {value: state.title, on: {input: (e) => { state.title = e.target.value; }}})),
          h("label", {}, "Candidates (comma-separated)", h("input", {value: state.candidates.join(", "), on: {input: (e) => {
            state.candidates = e.target.value.split(",").map((v) => v.trim()).filter(Boolean);
          }}}))),
        h("div", {class: "stack"},
          state.constraints.map((c, idx) => h("div", {class: "constraint"},
            h("label", {}, "Metric", h("input", {value: c.metric, on: {input: (e) => { c.metric = e.target.value; }}})),
            h("label", {}, "Operator", makeSelect(["<=", ">=", "=="], c.op, (v) => { c.op = v; }, "Operator")),
            h("label", {}, "Value", h("input", {type: "number", step: "any", value: String(c.value), on: {input: (e) => { c.value = e.target.value; }}})),
            h("label", {}, "Unit", h("input", {value: c.unit, on: {input: (e) => { c.unit = e.target.value; }}})),
            button("Remove", () => { state.constraints.splice(idx, 1); render(); }, "small"))))),

      panel(
        h("h2", {}, "Step B · Import documents (local only)"),
        h("p", {class: "hint"}, "Accepts text-layer PDFs up to 1 MiB / 20 pages. No OCR is performed on scanned image-only PDFs (HTTP 422 explicit fallback). Originals stay on this machine."),
        h("label", {}, "PDF document", pdfInput),
        pdfStatus,
        state.sources.length ? h("ul", {class: "records"}, state.sources.map((s, idx) =>
          h("li", {},
            h("strong", {}, `S${idx + 1}: ${s.title}`), " ",
            s.document_sha256 ? h("span", {class: "mono small-text"}, `sha256:${s.document_sha256.slice(0, 12)}…`) : pill("In-memory / synthetic", "warn"),
            list(s.pdf_tables).length ? h("span", {class: "small-text muted"}, ` · ${s.pdf_tables.length} table(s) w/ bbox`) : null,
            s.extraction_note ? h("div", {class: "small-text muted"}, s.extraction_note) : null)))
          : empty("No documents imported yet.")),

      panel(
        h("div", {class: "section-head"},
          h("h2", {}, "Step C · Review structured evidence & comparability"),
          button("+ Add manual row", addManualRow, "small")),
        warnings.length ? h("div", {class: "callout", role: "alert"},
          h("strong", {}, "Comparability warnings (review before approving): "),
          h("ul", {}, warnings.map((w) => h("li", {}, w)))) : null,
        state.rows.length ? h("div", {class: "table-scroll"},
          h("table", {class: "benchmark-table compare-table"},
            h("thead", {}, h("tr", {},
              h("th", {}, "Confirm"), h("th", {}, "Candidate"), h("th", {}, "Metric"),
              h("th", {}, "Value"), h("th", {}, "Unit"), h("th", {}, "Tax"),
              h("th", {}, "Period"), h("th", {}, "Scope"), h("th", {}, "Source / Method"))),
            h("tbody", {}, state.rows.map((r) => h("tr", {},
              h("td", {}, h("input", {type: "checkbox", checked: r.confirmed, "aria-label": `Confirm ${r.row_id}`,
                on: {change: (e) => { r.confirmed = e.target.checked; }}})),
              h("td", {}, h("input", {value: r.candidate, "aria-label": "Candidate", on: {input: (e) => { r.candidate = e.target.value; }}})),
              h("td", {}, h("input", {value: r.metric, "aria-label": "Metric", on: {input: (e) => { r.metric = e.target.value; }}})),
              h("td", {}, h("input", {value: r.raw_value, "aria-label": "Raw value", on: {input: (e) => { r.raw_value = e.target.value; }}}),
                r.original_value && r.raw_value !== r.original_value ? h("div", {class: "small-text muted"}, `orig: ${r.original_value}`) : null),
              h("td", {}, h("input", {value: r.raw_unit, "aria-label": "Unit", on: {input: (e) => { r.raw_unit = e.target.value; }}})),
              h("td", {}, makeSelect(TAX_OPTIONS, r.tax_basis, (v) => { r.tax_basis = v; render(); }, "Tax basis")),
              h("td", {}, makeSelect(PERIOD_OPTIONS, r.period, (v) => { r.period = v; render(); }, "Period")),
              h("td", {}, makeSelect(SCOPE_OPTIONS, r.test_scope, (v) => { r.test_scope = v; render(); }, "Test scope")),
              h("td", {},
                h("div", {class: "mono small-text"}, `${r.source_id} · ${r.locator}`),
                pill(r.extraction_method, r.extraction_method === "table" ? "good" : "unknown"),
                r.bbox ? h("div", {class: "small-text muted mono"}, `bbox [${r.bbox.join(", ")}]`) : null))))))
          : empty("No extracted rows yet. Import a PDF or load the synthetic sample.")),

      panel(
        h("h2", {}, "Step D & E · Deterministic-first evaluation & review"),
        h("p", {class: "hint"}, "Runs adaptive mode locally with consent=false: evaluates exact Decimal SI units and hard constraints with ZERO model calls. You can then record a version-bound human review or add a contradictory report to reopen."),
        h("div", {class: "row"},
          button("Evaluate deterministically (0 API calls)", (e) => submitDeterministic(e.currentTarget), "primary")))
    );
  };

  render();
  return [container];
}
