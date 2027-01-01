const svgNamespace = "http://www.w3.org/2000/svg";
const positive = ["approved", "available", "supported", "succeeded", "completed", "synced", "verified", "known", "pass", "passed", "healthy", "ready", "live", "selected", "eligible"];
const caution = ["unverified", "unknown", "qualified", "partial", "insufficient", "insufficient_evidence", "configured", "cost_policy", "possible", "probable", "scope_unresolved", "provisional", "hypothesis", "waiting", "awaiting_review"];
const negative = ["rejected", "blocked", "failed", "disputed", "contradicted", "unavailable", "excluded", "fail", "error", "missing"];
const active = ["running", "queued", "pending", "in_progress"];

export const keyName = (key) => String(key || "Unknown").replaceAll("_", " ").replaceAll("-", " ").replace(/^./, (s) => s.toUpperCase());
export const list = (data) => Array.isArray(data) ? data : data == null ? [] : [data];
export const exists = (data) => Array.isArray(data) ? data.length > 0 : data && Object.keys(data).length > 0;
export const words = (data, fallback = "Unknown") => data == null || data === "" ? fallback : String(data);
export const short = (id) => words(id).slice(0, 12);
const todayDate = new Intl.DateTimeFormat(undefined, {month: "short", day: "numeric", year: "numeric"});
const hourTime = new Intl.DateTimeFormat(undefined, {hour: "numeric", minute: "2-digit", second: "2-digit"});
const date = (raw, formatter = todayDate) => {
  const parsed = typeof raw === "number" && raw < 1e12 ? new Date(raw * 1000) : new Date(raw);
  return raw && !Number.isNaN(parsed.valueOf()) ? formatter.format(parsed) : "Time unavailable";
};

export function h(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (value == null || value === false) continue;
    if (key === "on") {
      for (const [event, handler] of Object.entries(value)) node.addEventListener(event, handler);
    } else if (key === "class") {
      node.className = value;
    } else {
      node.setAttribute(key, value === true ? "" : value);
    }
  }
  for (const child of children.flat(Infinity)) {
    if (child != null && child !== false) node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

const link = (label, href, type = "") => h("a", {href, class: type}, label);
export const button = (label, onClick, classes = "", extra = {}) =>
  h("button", {type: "button", class: `button ${classes}`, on: {click: onClick}, ...extra}, label);
export const panel = (...children) => h("section", {class: "panel stack"}, children);
export const empty = (message) => h("p", {class: "empty"}, message);
const pageHead = (title, description, extra = []) =>
  h("header", {class: "page-head"}, h("h1", {}, title), h("p", {}, description), extra);

export function pill(text, tone) {
  const status = String(text || "unknown").toLowerCase();
  const style = tone || (positive.includes(status) ? "good"
    : negative.includes(status) ? "bad"
    : caution.includes(status) ? "warn"
    : active.includes(status) ? "accent" : null);
  const label = status === "awaiting_review" ? "Awaiting human review" : keyName(text);
  return h("span", {class: "pill", "data-tone": style}, label);
}

function valueNode(data) {
  if (data == null) return h("span", {class: "muted"}, "Unknown");
  if (Array.isArray(data)) {
    return data.length ? h("ul", {class: "records"}, data.map((item) => h("li", {}, valueNode(item)))) : h("span", {class: "muted"}, "None recorded");
  }
  if (typeof data === "object") return facts(data);
  if (typeof data === "boolean") return h("span", {}, data ? "Yes" : "No");
  return h("span", {}, data);
}

export function facts(data, hidden = []) {
  return h("dl", {class: "facts"}, Object.entries(data || {})
    .filter(([key]) => !hidden.includes(key))
    .map(([key, value]) => h("div", {}, h("dt", {}, keyName(key)), h("dd", {}, valueNode(value)))));
}

function sectionArtifact(label, data, missing) {
  return panel(h("h2", {}, label), exists(data) ? valueNode(data) : empty(missing));
}

function trajectory() {
  const graph = document.createElementNS(svgNamespace, "svg");
  graph.setAttribute("class", "trajectory");
  graph.setAttribute("viewBox", "0 0 490 230");
  graph.setAttribute("aria-hidden", "true");
  const paths = [
    ["M0 31 C134 28 115 115 249 115 S392 32 490 32", "shadow-curve"],
    ["M0 50 C134 46 115 115 249 115 S392 65 490 65", ""],
    ["M0 70 C134 70 115 115 249 115 S392 97 490 97", "shadow-curve"],
    ["M0 115 H490", "strong-curve"],
    ["M0 156 C134 158 115 115 249 115 S392 137 490 137", "shadow-curve"],
    ["M0 182 C134 184 115 115 249 115 S392 169 490 169", ""],
    ["M0 203 C134 207 115 115 249 115 S392 195 490 195", "shadow-curve"],
  ];
  for (const [d, style] of paths) {
    const path = document.createElementNS(svgNamespace, "path");
    path.setAttribute("d", d);
    path.setAttribute("class", style);
    graph.append(path);
  }
  for (const [x, y, radius] of [[0, 50, 4], [0, 115, 4], [0, 182, 4], [249, 115, 7], [442, 69, 3], [447, 165, 3]]) {
    const node = document.createElementNS(svgNamespace, "circle");
    for (const [key, value] of Object.entries({cx: x, cy: y, r: radius})) node.setAttribute(key, value);
    if (radius === 7) node.setAttribute("class", "origin-node");
    graph.append(node);
  }
  return graph;
}

export function historyView(runs) {
  const hero = h("section", {class: "hero"},
    trajectory(), h("div", {class: "hero-content"},
      h("h1", {}, "Intelligence through disagreement"),
      h("p", {}, "Compare independent arguments, trace their evidence, and decide what holds up."),
      h("div", {class: "row"},
        link("New investigation", "#/new", "button"),
        link("Try the synthetic dossier", "#/new/demo", "button secondary"))));
  const entries = list(runs);
  const register = h("section", {},
    h("div", {class: "section-head"}, h("h2", {}, "Investigations"), h("span", {class: "muted small-text"}, `${entries.length} ${entries.length === 1 ? "run" : "runs"}`)),
    entries.length ? h("div", {class: "panel listing"},
      entries.map((run) => h("a", {class: "file-row", href: runHref(run.id)},
        h("span", {}, h("span", {class: "file-title"}, run.title || run.objective || "Untitled investigation"),
          run.objective ? h("span", {class: "file-objective"}, run.objective) : null,
          h("span", {class: "file-meta"}, `Version ${run.version ?? 1} · ${modeLabel(run.mode)}${run.source_count == null ? "" : ` · ${run.source_count} sources`}`)),
        pill(run.verdict || run.status),
        h("span", {class: "file-date"}, date(run.created_at)))))
      : panel(empty("No investigations yet. Start with your own question or load the synthetic procurement dossier.")));
  return [hero, register];
}

export const modes = {
  adaptive: ["Adaptive (deterministic-first)", "Runs exact Quorum checks with zero LLM calls when structured evidence suffices; escalates only on ambiguity or conflict."],
  verified: ["Verified council", "Research, independent openings, review, claim verification and Irys persistence."],
  deep: ["Deep verification", "Verified council plus one more bounded verifier pass on unresolved material claims."],
  council: ["Adversarial council", "Independent openings, anonymous peer review and synthesis."],
  vote: ["Independent vote", "Compare seats using a finite decision with no peer review."],
  single: ["Single model", "Use one model for a bounded baseline answer."],
};
const modeLabel = (mode) => modes[mode]?.[0] || keyName(mode);
export const runHref = (id, pane = "overview") => "#/run/" + encodeURIComponent(id) + "/" + pane;
const dossierHref = (run, pane = "overview", version = run.replayVersion) =>
  run.replay ? "#/replay/" + (version === 2 ? "2/" : "") + pane : runHref(run.id, pane);
const dossierExport = (run, format) => run.replay
  ? "/v1/replay/export?format=" + format + "&version=" + (run.replayVersion || 1)
  : "/v1/runs/" + encodeURIComponent(run.id) + "/export?format=" + format;

function eventLabel(event) {
  return event.message || event.description || event.label || keyName(event.kind || event.type || event.phase || event.event || event.status);
}

function timeline(run) {
  const events = list(run.events);
  const latest = (items) => h("ol", {class: "timeline"}, items.slice().reverse().map((entry) => {
    const time = entry.created_at || entry.timestamp || entry.at || entry.time;
    return h("li", {}, h("strong", {class: "small-text"}, typeof entry === "string" ? entry : eventLabel(entry)),
      time ? h("time", {}, date(time, hourTime)) : null);
  }));
  return panel(h("h2", {}, "Activity"),
    events.length ? latest(events.slice(-8)) : empty("Events appear as the run advances."),
    events.length > 8 ? h("details", {}, h("summary", {}, `Earlier activity (${events.length - 8})`),
      latest(events.slice(0, -8))) : null);
}

function reopenedCount(reconciliation) {
  const decisions = reconciliation?.reopened_decisions;
  return Array.isArray(decisions) ? decisions.length : Number(decisions) || 0;
}

function irysCard(run) {
  const {irys, id: runId, replay} = run;
  const data = irys || {};
  const status = data.status || data.state || "unverified";
  const reconciliation = data.parent_reconciliation;
  const reopened = reopenedCount(reconciliation);
  const receiptCount = list(data.events || data.receipts).length;
  return panel(h("div", {class: "section-head"}, h("h2", {}, "Irys record"), pill(status)),
    data.board_id ? h("p", {class: "mono"}, data.board_id)
      : runId ? empty("No Blackboard board has been acknowledged for this run.") : null,
    runId && status === "synced" ? h("a", {class: "button small", download: "modelverse-blackboard.json",
      href: dossierExport(run, "irys")}, "Download Blackboard report") : null,
    replay ? h("p", {class: "small-text muted"}, "This is the captured persistence receipt.") : null,
    exists(data) ? facts(data, ["status", "state", "board_id", "report", "records", "export", "schemas", "receipts", "events", "links", "grounding", "parent_reconciliation"]) : null,
    reconciliation ? h("details", {}, h("summary", {}, `Parent board · ${reopened} reopened ${reopened === 1 ? "decision" : "decisions"}`),
      valueNode(reconciliation)) : null,
    data.schemas ? h("details", {}, h("summary", {}, "Discovered MCP schemas"), valueNode(data.schemas)) : null,
    receiptCount ? h("details", {}, h("summary", {}, `Revision receipts (${receiptCount})`), valueNode(data.events || data.receipts)) : null,
    data.links || data.grounding ? h("details", {}, h("summary", {}, "Grounding and relation checks"),
      facts({grounding: data.grounding, links: data.links})) : null,
    data.report || data.export ? h("details", {}, h("summary", {}, "Blackboard export"),
      valueNode(data.report || data.export)) : null);
}

function overview(run) {
  const art = run.artifacts || {};
  return [
    sectionArtifact("Frozen brief", run.brief, "The brief is recorded when preflight begins."),
    sectionArtifact("MOSAIC research", art.research, "Research findings will appear after the brief is frozen."),
    invocationPanel(run.invocations, run.request || run.brief?.budget),
  ];
}

function invocationPanel(invocations, budget = {}) {
  const calls = list(invocations);
  const metered = calls.filter((call) => Number.isInteger(call.usage?.input_tokens) && Number.isInteger(call.usage?.output_tokens));
  const knownTokens = metered.reduce((total, call) => total + call.usage.input_tokens + call.usage.output_tokens, 0);
  const number = new Intl.NumberFormat();
  const usageLabel = metered.length ? `${number.format(knownTokens)} reported tokens${metered.length < calls.length ? " (partial)" : ""}`
    : "Token usage unavailable";
  return panel(h("div", {class: "section-head"}, h("h2", {}, "Model calls"),
    h("span", {class: "small-text muted"}, `${calls.length}${budget?.max_calls ? ` / ${budget.max_calls}` : ""} attempts · ${usageLabel}`)),
    calls.length ? h("div", {class: "stack"}, calls.map((call, index) =>
    h("details", {class: "route-row"}, h("summary", {},
      `${index + 1}. ${keyName(call.stage || call.phase)} `,
      pill(call.status || call.state), h("span", {class: "muted small-text"},
        ` ${words(call.effective_model || call.requested_model || call.model)}`)), facts(call))))
    : empty("No model attempts recorded."));
}

function forum(run) {
  const {openings, reviews, revisions} = run.artifacts || {};
  const modelIdentities = list(openings).map((opening) => opening.effective_model || opening.model).filter(Boolean);
  const distinct = new Set(modelIdentities).size;
  const unknown = list(openings).length - modelIdentities.length;
  const repeats = modelIdentities.length - distinct;
  const context = exists(openings) ? h("p", {class: repeats || unknown ? "callout" : "muted small-text"},
    `${list(openings).length} opening seats across ${distinct} recorded model ${distinct === 1 ? "identity" : "identities"}.`,
    repeats ? ` ${repeats} ${repeats === 1 ? "seat shares" : "seats share"} a model used by another opening.` : "",
    unknown ? ` ${unknown} opening ${unknown === 1 ? "identity is" : "identities are"} unknown.` : "") : null;
  return [
    context,
    artifactCards("Independent openings", openings, "No openings have cleared the independence barrier yet.", (record) => record.role || record.seat || record.position),
    artifactCards("Anonymous peer review", reviews, "A completed council can publish peer objections here.", (record) => record.seat || record.target || "Review"),
    artifactCards("Revisions", revisions, "No revisions recorded.", (record) => record.seat || record.action || "Revision"),
    sectionArtifact("Recorded dissent", run.decision?.dissent, "Surviving objections are included when a dossier is available."),
  ];
}

function artifactCards(title, data, none, titleFor) {
  if (!exists(data) || !Array.isArray(data)) return sectionArtifact(title, data, none);
  return panel(h("h2", {}, title), h("div", {class: "columns"}, data.map((record) => {
    const {model, status, effective_model: identity} = record;
    return h("article", {class: "route-row"},
      h("h3", {}, titleFor(record) || "Council artifact"),
      identity || model || status ? h("p", {class: "small-text muted"}, identity || model || keyName(status)) : null,
      facts(record));
  })));
}

function originFor(sourceId, origins) {
  return origins.find((origin) => origin.source === sourceId || origin.source_id === sourceId);
}

function sourceLocator(linked) {
  return linked.source ?? linked.source_id ?? linked.id;
}

export function sourceAnchor(sourceId) {
  return "source-" + encodeURIComponent(words(sourceId));
}

function evidenceRef(linked, sourceMap, revealSource) {
  if (typeof linked !== "object") return h("p", {}, linked);
  const sourceId = sourceLocator(linked);
  const title = sourceMap.get(sourceId)?.title || sourceId || "Unknown source";
  const source = sourceMap.has(sourceId)
    ? button(title, () => revealSource(sourceId), "small")
    : h("strong", {}, title);
  return h("div", {class: "evidence-link"},
    h("div", {class: "row"}, source, linked.locator ? h("span", {class: "mono"}, linked.locator) : null,
      linked.integrity ? h("span", {class: "small-text muted"}, `Quote ${keyName(linked.integrity).toLowerCase()}`) : null,
      linked.semantic ? pill(linked.semantic) : null),
    linked.quote || linked.excerpt ? h("blockquote", {}, linked.quote || linked.excerpt) : null,
    exists(Object.fromEntries(Object.entries(linked).filter(([key]) => !["source", "source_id", "id", "locator", "integrity", "semantic", "quote", "excerpt"].includes(key))))
      ? facts(linked, ["source", "source_id", "id", "locator", "integrity", "semantic", "quote", "excerpt"]) : null);
}

function sourceEntry(record, index, origins) {
  const sourceId = record.id || record.source_id || `S${index + 1}`;
  const origin = originFor(sourceId, origins);
  const text = record.text || record.content || record.full_text;
  return h("details", {class: "source-entry", id: sourceAnchor(sourceId)},
    h("summary", {}, `${sourceId} ${record.title || "Source"}`, origin ? pill(origin.status || "unknown") : null),
    origin ? h("p", {class: "callout small-text"}, `Origin ${words(origin.status === "known" && record.origin || origin.group || origin.root)}${origin.basis ? ` · ${origin.basis}` : ""}`) : null,
    record.extraction_note ? h("p", {class: "callout small-text"}, record.extraction_note) : null,
    facts(record, ["text", "content", "full_text", "passages", "title", "id", "source_id", "pdf_page_starts", "pdf_tables", "extraction_note"]),
    record.pdf_page_starts?.length ? h("details", {}, h("summary", {}, "PDF pages"),
      h("ul", {class: "records"}, record.pdf_page_starts.map((line, index) =>
        h("li", {}, `Page ${index + 1} starts at line ${line}`)))) : null,
    exists(record.pdf_tables) ? h("details", {}, h("summary", {}, `Extracted tables (${list(record.pdf_tables).length})`),
      list(record.pdf_tables).map((tbl) => h("div", {class: "route-row stack"},
        h("div", {class: "mono small-text"}, `Page ${tbl.page} · Table ${tbl.table_index} · ${tbl.extraction_method || "table"}${tbl.bbox ? ` · bbox [${tbl.bbox.join(", ")}]` : ""}`),
        h("ul", {class: "records"}, list(tbl.rows).map((r) => h("li", {class: "mono small-text"}, `R${r.row_index}: ${list(r.cells).join(" | ")}`)))))) : null,
    text ? h("pre", {class: "source-text", tabindex: 0}, text) : null,
    exists(record.passages) ? h("details", {}, h("summary", {}, "Passages"), valueNode(record.passages)) : null);
}

function measurementDisputes(disputes, reveal) {
  if (!exists(disputes)) return null;
  function measurements(title, rows) {
    return h("div", {}, h("h4", {}, title),
      h("ul", {class: "records"}, list(rows).map((row) => h("li", {},
        reveal && row.source ? button(`${row.source} ${row.locator || ""}`, () => reveal(row.source), "small")
          : h("strong", {}, `${row.source || "Source"} ${row.locator || ""}`),
        " ", row.quote || row.value))));
  }
  return panel(h("h2", {}, "Measurement disputes"), list(disputes).map((dispute) =>
    h("article", {class: "route-row stack"},
      h("div", {class: "section-head"}, h("h3", {}, `${dispute.candidate} · ${dispute.metric}`), pill(dispute.status)),
      h("p", {class: "small-text muted"}, dispute.reason),
      h("div", {class: "columns"}, measurements("Primary measurements", dispute.primary),
        measurements("Secondary reports", dispute.reports)))));
}

function evidence(run) {
  const data = run.artifacts?.verification || {};
  const claims = list(data.claims || run.claims);
  const origins = list(data.origins || data.origin_groups);
  const sources = list(run.sources);
  const sourceMap = new Map(sources.map((source, index) => [source.id || source.source_id || `S${index + 1}`, source]));
  const counts = new Map();
  for (const item of origins) {
    const key = item.group || item.root;
    if (key && !["unknown", "possible", "probable"].includes(item.status)) {
      if (!counts.has(key)) counts.set(key, new Set());
      counts.get(key).add(item.source || item.source_id);
    }
  }
  const shared = Array.from(counts).filter(([, members]) => members.size > 1);
  const unresolved = origins.filter((origin) => origin.shared && origin.status !== "known");
  const phaseSummary = {eligible: data.eligible, provisional: data.provisional, excluded: data.excluded};
  const claimGrid = h("div", {class: "claims"});
  const query = h("input", {type: "search", placeholder: "Find a claim", "aria-label": "Search claims", on: {input: updateClaims}});
  const filter = h("select", {"aria-label": "Filter claims", on: {change: updateClaims}},
    h("option", {value: ""}, "All claims"),
    h("option", {value: "contested"}, "Contested and unresolved"),
    h("option", {value: "supported"}, "Supported"));
  function revealSource(sourceId) {
    const details = document.getElementById(sourceAnchor(sourceId));
    if (details) {
      details.open = true;
      details.querySelector("summary").focus();
    }
  }
  function updateClaims() {
    const selection = filter.value;
    const search = query.value.trim().toLowerCase();
    const results = claims.filter((claim) => {
      const status = String(claim.status || "").toLowerCase();
      const matchesStatus = !selection || (selection === "supported" ? status === selection : status !== "supported");
      const statement = String(claim.statement || claim.claim || claim.id || "").toLowerCase();
      return matchesStatus && (!search || statement.includes(search));
    });
    claimGrid.replaceChildren(...(results.length ? results.map((claim) =>
      h("details", {class: "claim"},
        h("summary", {}, claim.statement || claim.claim || claim.id || "Claim", pill(claim.status)),
        facts(claim, ["statement", "claim", "status", "links", "evidence"]),
        list(claim.links || claim.evidence).map((linked) => evidenceRef(linked, sourceMap, revealSource))))
      : [empty(claims.length ? "No claims match this filter." : "No claims have been verified for this run.")]));
  }
  updateClaims();
  return [
    panel(h("div", {class: "section-head"}, h("h2", {}, "Claim matrix")),
      claims.length ? h("div", {class: "claim-controls"}, query, filter) : null,
      shared.length ? h("div", {class: "stack"}, shared.map(([group, members]) => {
        const ids = Array.from(members);
        const documented = ids.map((id) => sourceMap.get(id)?.origin).find(Boolean);
        return h("p", {class: "callout"}, `${ids.length} sources share one recorded origin: ${documented || group} (${ids.join(", ")}).`);
      })) : null,
      unresolved.length ? h("p", {class: "callout"}, `Shared content or identifiers recorded. Upstream origin remains unknown for ${unresolved.map((entry) => entry.source || entry.source_id).join(", ")}.`) : null,
      claimGrid),
    measurementDisputes(data.measurement_disputes, revealSource),
    panel(h("h2", {}, "Sources and lineage"),
      sources.length ? sources.map((record, index) => sourceEntry(record, index, origins)) : empty("No source records are available.")),
    panel(h("h2", {}, "Constraint checks"), exists(data.constraints) ? [
      facts(phaseSummary), h("div", {class: "stack"}, list(data.constraints).map((constraint) =>
        h("details", {class: "route-row"}, h("summary", {},
          `${constraint.candidate || "Candidate"} · ${constraint.metric || "Constraint"} `, pill(constraint.status)), facts(constraint)))),
    ] : empty("No hard-constraint results have been recorded.")),
    exists(origins) ? sectionArtifact("Origin audit", origins, "") : null,
  ];
}

function revisionForm(run, version, actions) {
  return h("form", {class: "stack", on: {submit: (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = {version, objective: form.get("objective").trim() || undefined, consent: form.get("consent") !== null};
    const text = form.get("text").trim();
    if (text) payload.additional_sources = [{title: form.get("title").trim() || "Revision evidence", text}];
    actions.revise(payload, event.submitter);
  }}},
  h("label", {}, "Updated objective", h("textarea", {name: "objective", placeholder: run.objective || "", maxlength: "3500", "data-preserve": "revision-objective"})),
  h("label", {}, "Additional source title", h("input", {name: "title", maxlength: "180", "data-preserve": "revision-title"})),
  h("label", {}, "Additional source text", h("textarea", {name: "text", maxlength: "16000", "data-preserve": "revision-text"})),
  h("label", {class: "check"}, h("input", {type: "checkbox", name: "consent", required: true}), "I consent to remote inference for the revised dossier"),
  h("div", {}, h("button", {class: "button", type: "submit"}, "Start revised investigation")));
}

function sourceLinks(run, references) {
  return h("div", {class: "row"}, list(references).map((ref) => typeof ref === "string"
    ? link(`Source ${ref}`, `${dossierHref(run, "evidence")}/${encodeURIComponent(ref)}`, "button small")
    : valueNode(ref)));
}

function decisionView(run, actions) {
  const decision = run.decision || run.artifacts?.decision;
  const version = run.version || decision?.version || 1;
  const allowedRevision = !run.replay && !run.superseded_by && ["awaiting_review", "completed", "blocked", "qualified", "failed", "cancelled", "partial"].includes(run.status);
  const exportFormats = ["json", "md", "html"].map((type) =>
    h("a", {class: "button small", download: `modelverse-${short(run.id)}.${type}`, href: dossierExport(run, type)},
      type === "md" ? "Markdown" : type.toUpperCase()));
  const approvalsOpen = !run.replay && !run.review && !run.superseded_by && exists(decision) && ["blocked", "awaiting_review"].includes(run.status);
  const review = approvalsOpen ? h("form", {class: "stack", on: {submit: (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    actions.review({version, decision: form.get("decision"), reason: form.get("reason").trim()}, event.submitter);
  }}},
  h("label", {}, "Advisory decision",
    h("select", {name: "decision"},
      h("option", {value: "approve", disabled: run.status === "blocked"}, "Approve this version"),
      h("option", {value: "reject"}, "Reject this version"), h("option", {value: "revise"}, "Request revision"))),
  h("label", {}, "Reason", h("textarea", {name: "reason", required: true, maxlength: "1500", "data-preserve": "review-reason"})),
  h("div", {}, h("button", {class: "button primary", type: "submit"}, "Record review"))) : null;
  const alternativeRows = list(decision?.alternatives);
  return [
    exists(decision) ? panel(h("div", {class: "section-head"}, h("h2", {}, "Decision dossier"), pill(decision.verdict || run.verdict)),
      h("span", {class: "muted small-text"}, `Proposal version ${version}`),
      decision.selected ? h("h3", {class: "selected-candidate"}, decision.selected) : null,
      decision.recommendation ? h("p", {}, decision.recommendation) : null,
      alternativeRows.length && alternativeRows.every((item) => item?.candidate && item?.status)
        ? h("ul", {class: "candidate-list"}, alternativeRows.map((option) => h("li", {},
          h("strong", {}, option.candidate), pill(option.status)))) : null,
      exists(decision.selected_evidence) ? sourceLinks(run, decision.selected_evidence) : null,
      list(decision.uncertainties).length ? h("div", {class: "stack"}, h("h3", {}, "Uncertainties"), valueNode(decision.uncertainties)) : null)
      : panel(h("h2", {}, "Decision dossier"),
        empty(run.status === "blocked" ? "This run stopped before synthesis. Review the recorded issue and revise the inputs if needed." : "A dossier will appear when this run reaches synthesis.")),
    exists(decision?.unresolved_positions) ? panel(h("h2", {}, "Unresolved positions"),
      list(decision.unresolved_positions).map((record) => h("article", {class: "route-row stack"},
        h("div", {class: "section-head"}, h("h3", {}, record.seat || "Council seat"), pill("unverified", "warn")),
        h("p", {}, record.position || "No candidate position recorded."),
        record.reason ? h("p", {class: "small-text muted"}, record.reason) : null))) : null,
    exists(decision?.dissent) ? sectionArtifact("Dissent", decision.dissent, "") : null,
    measurementDisputes(decision?.measurement_disputes),
    panel(h("h2", {}, "Human review"), run.review ? valueNode(run.review) : null,
      review, !review && !run.review ? empty("This run has no recorded human review.") : null,
      allowedRevision ? h("details", {}, h("summary", {}, "Create a new version"), revisionForm(run, version, actions)) : null,
      run.superseded_by || (run.replay && run.replayVersion === 1)
        ? link("Open the newer version", run.replay ? dossierHref(run, "decision", 2) : runHref(run.superseded_by), "button small") : null),
    exists(decision) ? panel(h("h2", {}, "Dossier audit"),
      exists(decision.rubric_mapping) ? h("details", {}, h("summary", {}, "Assessment rubric"),
        h("div", {class: "stack"}, list(decision.rubric_mapping).map((criterion) => h("article", {class: "route-row stack"},
          h("div", {class: "section-head"}, h("h3", {}, criterion.criterion || "Criterion"), pill(criterion.assessment)),
          h("p", {class: "small-text muted"}, `Rubric weight ${criterion.weight}%`),
          h("p", {}, criterion.basis),
          criterion.source_refs?.length ? sourceLinks(run, criterion.source_refs) : null)))) : null,
      exists(decision.experiments) ? h("details", {}, h("summary", {}, "Validation experiments"), valueNode(decision.experiments)) : null,
      exists(decision.peer_objections) ? h("details", {}, h("summary", {}, "Peer objections"), valueNode(decision.peer_objections)) : null,
      h("details", {}, h("summary", {}, "Record metadata"), facts(decision, ["recommendation", "selected",
        "verdict", "version", "uncertainties", "unresolved_positions", "dissent", "measurement_disputes", "experiments", "peer_objections", "rubric_mapping", "selected_evidence"]))) : null,
    panel(h("div", {class: "section-head"}, h("h2", {}, "Export dossier"),
      h("div", {class: "row"}, exportFormats))),
  ];
}

function stageRail(run) {
  const {artifacts: art = {}} = run;
  const stages = [
    ["preflight", "Brief", Boolean(run.brief)],
    ["research", "Research", exists(art.research)],
    ["openings", "Openings", exists(art.openings)],
    ...["verified", "deep", "council"].includes(run.mode) ? [["review", "Peer review", exists(art.reviews) && exists(art.revisions)]] : [],
    ...["verified", "deep"].includes(run.mode) ? [["verify", "Verification", exists(art.verification)], ["irys", "Blackboard", run.irys?.status === "synced"]] : [],
    ["decision", "Dossier", Boolean(run.decision)],
  ];
  let phase = run.phase;
  if (phase === "revision") phase = "review";
  if (phase === "synthesize") phase = "decision";
  return h("ol", {class: "stage-rail", "aria-label": "Run checkpoints"}, stages.map(([key, title, complete]) => {
    const current = key === phase;
    return h("li", {"data-complete": complete ? "yes" : "no", "aria-current": current ? "step" : null},
      h("span", {class: "stage-dot", "aria-hidden": "true"}, complete ? "✓" : current ? "•" : ""),
      h("span", {}, title),
      h("span", {class: "sr"}, complete ? "checkpoint saved" : current ? keyName(run.status) : "pending"));
  }));
}

function recoveryBudget(run, actions) {
  const existingCap = run.request?.max_calls;
  if (run.budget_amendments?.length || run.error?.code === "irys_pending" || !Number.isInteger(existingCap)) return null;
  const calls = h("input", {type: "number", name: "max_calls", min: existingCap, max: 32, value: existingCap, required: true});
  const seconds = h("input", {type: "number", name: "extend_seconds", min: 0, max: 600, value: 0, required: true});
  const error = h("p", {class: "small-text", role: "status"});
  return h("details", {class: "route-row recovery"},
    h("summary", {}, "Adjust recovery limits"),
    h("form", {class: "stack", on: {submit: (event) => {
      event.preventDefault();
      const maxCalls = Number(calls.value);
      const extension = Number(seconds.value);
      if (maxCalls === existingCap && extension === 0) {
        error.textContent = "Raise the attempt cap or add recovery time.";
        return;
      }
      error.textContent = "";
      const data = {extend_seconds: extension};
      if (maxCalls > existingCap) data.max_calls = maxCalls;
      actions.resumeAmended(data, event.submitter);
    }}},
    h("p", {class: "hint"}, "One recovery adjustment can increase attempts or time. The frozen brief, saved work and credit cap are preserved."),
    h("div", {class: "columns"},
      h("label", {}, "Maximum total attempts", calls), h("label", {}, "Extra seconds", seconds)),
    error, h("div", {}, h("button", {class: "button small", type: "submit"}, "Resume with adjusted limits"))));
}

function uncertainMeteredRetry(actions) {
  const consent = h("input", {type: "checkbox", required: true});
  return h("form", {class: "callout stack", on: {submit: (event) => {
    event.preventDefault();
    actions.resumeAmended({retry_uncertain: true}, event.submitter);
  }}},
  h("p", {}, "The provider may have billed the last metered request. Its existing credit reservation remains held."),
  h("label", {class: "check"}, consent, "I authorize another metered attempt within the remaining budget."),
  h("div", {}, h("button", {class: "button small", type: "submit"}, "Authorize metered retry")));
}

export function runView(run, pane, actions) {
  const tabs = {overview: "Overview", council: "Council", evidence: "Evidence", decision: "Decision"};
  const crumb = run.replay ? h("a", {href: "#/welcome"}, "Start here") : h("a", {href: "#/"}, "Investigations");
  const inProgress = !run.replay && ["queued", "running", "waiting", "created", "pending"].includes(run.status);
  const retryable = !run.replay && ["failed", "cancelled", "partial", "interrupted"].includes(run.status);
  const reopened = reopenedCount(run.irys?.parent_reconciliation);
  const header = h("header", {class: "run-header"},
    h("div", {class: "row"}, crumb, h("span", {class: "muted small-text"}, short(run.id))),
    h("h1", {}, run.title || "Investigation"),
    h("p", {}, run.objective),
    h("div", {class: "row"},
      pill(run.status), run.verdict && run.verdict !== run.status ? pill(run.verdict) : null,
      h("span", {class: "muted small-text"}, `Version ${run.version || 1} · ${modeLabel(run.mode)}`),
      reopened ? pill(reopened + (reopened === 1 ? " prior decision reopened" : " prior decisions reopened"), "warn") : null,
      inProgress ? button("Cancel run", actions.cancel, "small critical") : null,
      retryable && !run.retry_uncertain_required ? button("Resume run", actions.resume, "small") : null,
      run.replay
        ? link(run.replayVersion === 2 ? "Original recorded decision" : "Reopened recorded decision",
          dossierHref(run, "decision", run.replayVersion === 2 ? 1 : 2), "button small")
        : [run.parent_id ? link("Previous version", runHref(run.parent_id), "button small") : null,
          run.superseded_by ? link("Newer version", runHref(run.superseded_by), "button small") : null]),
    run.replay ? h("p", {class: "callout"}, h("strong", {}, "Recorded demo. "), "This saved synthetic run is read-only. You can inspect both versions and download the captured artifacts.") : null,
    run.error ? h("div", {class: "callout"}, typeof run.error === "string" ? run.error : valueNode(run.error)) : null,
    retryable ? (run.retry_uncertain_required ? uncertainMeteredRetry(actions) : recoveryBudget(run, actions)) : null);
  const switcher = h("nav", {class: "switcher", "aria-label": "Investigation details"},
    Object.entries(tabs).map(([key, label]) => h("a", {href: dossierHref(run, key), "aria-current": key === pane ? "page" : null}, label)));
  const panelFor = {overview, council: forum, evidence, decision: (record) => decisionView(record, actions)};
  const detail = panelFor[pane] || overview;
  return [header, stageRail(run), switcher, h("div", {class: "run-workbench"},
    h("div", {class: "run-content stack"}, detail(run)),
    h("aside", {class: "run-aside stack", "aria-label": "Run activity and persistence"}, timeline(run), irysCard(run)))];
}

export function connectionsView(response, actions, runtime = null) {
  const routes = list(response.routes);
  const runtimeRoutes = list(runtime?.routes);
  return [pageHead("Connections", "Provider readiness, cost policy and Blackboard status."),
    h("div", {class: "stack"},
      runtime ? panel(h("h2", {}, "Product runtime routes (RC5.3)"),
        h("p", {class: "small-text muted"},
          "Isolated MODELVERSE_RUNTIME_* plane (development keys excluded). Free routes enforce hard zero-cost (no Gemini paid grounding, no OpenRouter paid fallback); Adaption DeepSeek uses separate metered runtime caps."),
        runtimeRoutes.length ? h("div", {class: "table-scroll", tabindex: 0, role: "region", "aria-label": "Product runtime route matrix"},
          h("table", {class: "benchmark-table"},
            h("thead", {}, h("tr", {}, ["Route", "Provider", "Family", "Role", "Model", "Status", "Pricing"]
              .map((label) => h("th", {scope: "col"}, label)))),
            h("tbody", {}, runtimeRoutes.map((route) =>
              h("tr", {},
                h("th", {scope: "row"}, route.id || "route"),
                h("td", {}, words(route.provider)),
                h("td", {}, words(route.family)),
                h("td", {}, keyName(route.role || "primary")),
                h("td", {}, words(route.model)),
                h("td", {}, pill(route.status || "missing")),
                h("td", {}, keyName(route.pricing_tier || "free_unconfirmed")))))))
          : empty("No product runtime routes are declared.")) : null,
      panel(h("h2", {}, "Inference routes"), routes.length ? h("div", {class: "status-grid"}, routes.map((route) =>
        h("article", {class: "route-row stack"},
          h("div", {class: "section-head"}, h("h3", {}, route.id || "Model route"), pill(route.status)),
          h("p", {class: "small-text"}, words(route.model, "Model identity unknown")),
          facts(route, ["id", "model", "status"]),
          route.cost_status === "free" && !["unavailable", "disabled", "missing_key"].includes(route.status)
            ? h("div", {}, button("Send test request", (event) => {
                actions.test(route.id, {consent: true}, event.currentTarget);
              }, "small"))
            : h("p", {class: "small-text muted"}, "The one-shot probe requires an available free route."))))
        : empty("No inference routes are configured.")),
      irysCard({irys: response.irys}),
      exists(response.usage) ? panel(h("h2", {}, "Local credit ledger"),
        h("p", {class: "small-text muted"}, "Reservations, settled usage and uncertain charges reflect this workspace. Provider account balances may be unknown."),
        valueNode(response.usage)) : null,
      panel(h("h2", {}, "Optional integrations"),
        exists(response.optional) ? valueNode(response.optional) : empty("No optional services have reported readiness.")))];
}

function countRatio(value) {
  if (!value || !Number.isFinite(value.total) || !Number.isFinite(value.count)) return "Unknown";
  return value.total === 0 ? "No evaluable cases" : `${value.count}/${value.total}`;
}

function resultTable(results) {
  return h("div", {class: "table-scroll", tabindex: 0, role: "region", "aria-label": "Benchmark strategy comparison"},
    h("table", {class: "benchmark-table"},
      h("thead", {}, h("tr", {}, ["Strategy", "Outcome", "Correctness", "Constraints", "Attempts", "Status"]
        .map((label) => h("th", {scope: "col"}, label)))),
      h("tbody", {}, results.map((result) =>
        h("tr", {},
          h("th", {scope: "row"}, result.run_id
            ? link(modeLabel(result.mode), runHref(result.run_id)) : modeLabel(result.mode),
            result.kind ? h("span", {class: "file-meta"}, keyName(result.kind)) : null),
          h("td", {}, result.selected || result.actual || "No selection"),
          h("td", {}, countRatio(result.correctness)),
          h("td", {}, countRatio(result.constraint_compliance)),
          h("td", {}, words(result.attempts)),
          h("td", {}, pill(result.verdict || result.status)))))));
}

export function evaluationView(response) {
  const cases = list(response.cases);
  const results = list(response.results);
  const controlled = response.deterministic;
  return [pageHead("Evaluation", "Compare strategies against labeled cases and inspect the recorded outcomes."),
    h("div", {class: "stack"},
      panel(h("h2", {}, "Benchmark results"), results.length ? resultTable(results) : empty("No comparative results have been recorded."),
        results.length ? h("details", {}, h("summary", {}, "Full benchmark records"),
          results.map((record, index) => h("details", {class: "route-row"},
            h("summary", {}, record.title || record.strategy || modeLabel(record.mode) || record.case_id || `Result ${index + 1}`),
            valueNode(record)))) : null),
      panel(h("h2", {}, "Evaluation cases"), cases.length ? cases.map((record, index) =>
        h("details", {class: "route-row"}, h("summary", {}, record.title || record.id || `Case ${index + 1}`), valueNode(record)))
        : empty("No evaluation cases are available.")),
      controlled ? panel(h("h2", {}, "Deterministic Quorum checks"),
        h("p", {}, `${controlled.passed}/${controlled.total} controlled cases passed. ${controlled.scope}`),
        h("details", {}, h("summary", {}, "Partitions and scope"), valueNode(controlled.partitions),
          valueNode(controlled.reported_limits))) : null,
      exists(response.limitations) ? panel(h("h2", {}, "Comparison limits"), valueNode(response.limitations)) : null)];
}
