import {button, empty, h, keyName, list, modes, panel, pill, words} from "./views.js";

const limits = {sourceCount: 12, sourceLength: 16000, fileLength: 52000, pdfBytes: 1048576};
const blankSource = () => ({title: "", text: "", kind: "other", identifier: "", origin: "", origin_basis: "", access: "full"});
const blankConstraint = () => ({metric: "", op: "<=", value: "", unit: ""});
const options = (values, current) => Object.entries(values)
  .map(([value, label]) => h("option", {value, selected: value === current}, label));

export function newDraft(response = {}) {
  return {
    title: "", objective: "", domain: "", target_users: "", rubric: [], candidates: [], desired_output: "",
    constraints: [], sources: [], mode: "verified", seats: [],
    max_calls: 13, max_seconds: 240, max_tokens: 1536,
    max_total_tokens: 250000, spend_cap_credits: 0,
    consent: false, allow_unknown_cost: false, ...response,
  };
}

function labelInput(label, state, key, attrs = {}, tag = "input") {
  const input = h(tag, {...attrs, on: {input: (event) => {
    state[key] = event.target.value;
    if (attrs.on?.input) attrs.on.input(event);
  }}});
  input.value = state[key] ?? "";
  return h("label", {}, label, input);
}

function selectInput(label, state, key, values, onChange) {
  return h("label", {}, label, h("select", {on: {change: (event) => {
    state[key] = event.target.value;
    if (onChange) onChange(event);
  }}}, options(values, state[key])));
}

function checkbox(label, checked, update, disabled = false) {
  return h("label", {class: "check"}, h("input", {type: "checkbox", checked, disabled,
    on: {change: (event) => update(event.target.checked)}}), h("span", {}, label));
}

function constraintForm(constraint, remove) {
  return h("div", {class: "constraint"},
    labelInput("Metric", constraint, "metric", {placeholder: "Purchase price", maxlength: "80"}),
    selectInput("Operator", constraint, "op", {"<=": "At most (≤)", ">=": "At least (≥)", "==": "Equal to (=)"}),
    labelInput("Value", constraint, "value", {type: "number", step: "any", inputmode: "decimal", placeholder: "3000"}),
    labelInput("Unit", constraint, "unit", {placeholder: "USD", maxlength: "40"}),
    button("Remove", remove, "small", {"aria-label": "Remove hard constraint"}));
}

function sourceForm(source, index, remove) {
  const extracted = Boolean(source.document_sha256);
  const preview = h("pre", {class: "source-text", tabindex: 0}, source.text);
  const summaryTitle = h("span", {}, source.title || `Source ${index + 1}`);
  const textLength = h("small", {class: "muted"}, source.text ? `${source.text.length} characters` : "No text");
  const textarea = labelInput("Source text", source, "text", {maxlength: limits.sourceLength, rows: "5", readonly: extracted,
    on: {input: () => {
      preview.textContent = source.text;
      textLength.textContent = source.text ? `${source.text.length} characters` : "No text";
    }}}, "textarea");
  const fileMessage = h("div", {class: "small-text muted", role: "status"});
  const fileInput = h("input", {type: "file", accept: ".txt,.md,.markdown,text/plain,text/markdown", on: {
    change: async (event) => {
      const file = event.target.files[0];
      if (!file) return;
      if (!/\.(txt|md|markdown)$/i.test(file.name) || file.size > limits.fileLength) {
        fileMessage.textContent = "Choose a UTF-8 text or Markdown file under 52 KB.";
        event.target.value = "";
        return;
      }
      try {
        const text = await file.text();
        if (text.includes("\u0000") || text.length > limits.sourceLength) {
          fileMessage.textContent = `Source text must have at most ${limits.sourceLength.toLocaleString()} characters.`;
          return;
        }
        source.text = text;
        preview.textContent = text;
        textarea.querySelector("textarea").value = text;
        textLength.textContent = `${text.length} characters`;
        if (!source.title) {
          source.title = file.name.replace(/\.[^.]+$/, "");
          summaryTitle.textContent = source.title;
          details.querySelector('input[name="source-title"]').value = source.title;
        }
        fileMessage.textContent = "File loaded. Review its text before starting.";
      } catch {
        fileMessage.textContent = "Could not read the file. Try pasting its text.";
      } finally {
        event.target.value = "";
      }
    },
  }});
  const details = h("details", {class: "source-entry source-form", open: !source.title},
    h("summary", {}, summaryTitle, " ", textLength),
    h("div", {class: "stack"},
      h("div", {class: "columns"},
        labelInput("Source title", source, "title", {name: "source-title", maxlength: "180",
          on: {input: () => { summaryTitle.textContent = source.title || `Source ${index + 1}`; }}}),
        selectInput("Source type", source, "kind", {other: "Other or unknown", primary: "Primary source", report: "Secondary report"})),
      extracted ? h("p", {class: "callout small-text"},
        source.extraction_note || "Extracted text retains the original PDF page numbering.") : h("label", {}, "Upload text or Markdown", fileInput),
      fileMessage, textarea,
      extracted ? h("p", {class: "small-text muted"}, "Source access: extracted text layer")
        : selectInput("Source access", source, "access", {full: "Full text", metadata: "Metadata only", unavailable: "Unavailable"}),
      h("details", {}, h("summary", {}, "Origin and identifier"),
        h("div", {class: "stack"},
          labelInput("Source identifier", source, "identifier", {maxlength: "240", placeholder: "DOI, canonical URL or report ID"}),
          labelInput("Documented origin", source, "origin", {maxlength: "180", placeholder: "Original publication or publisher"}),
          labelInput("Basis for origin", source, "origin_basis", {maxlength: "500", placeholder: "Exact source passage documenting the origin"}))),
      h("details", {}, h("summary", {}, "Preview source text"), preview),
      h("div", {}, button("Remove source", remove, "small critical"))));
  return details;
}

function readPdfPayload(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result).split(",", 2)[1]));
    reader.addEventListener("error", () => reject(new Error("The selected PDF could not be read.")));
    reader.readAsDataURL(file);
  });
}

function pdfIntake(extract, add) {
  const status = h("p", {class: "small-text", role: "status"});
  const picker = h("input", {type: "file", accept: ".pdf,application/pdf", on: {change: async () => {
    const file = picker.files[0];
    if (!file) return;
    if (!/\.pdf$/i.test(file.name) || file.size > limits.pdfBytes) {
      status.textContent = "Select one PDF of at most 1 MiB.";
      picker.value = "";
      return;
    }
    picker.disabled = true;
    status.textContent = "Extracting text locally…";
    try {
      const result = await extract({filename: file.name, data_base64: await readPdfPayload(file)});
      const source = result.source || result;
      if (add(source)) status.textContent = source.extraction_note || "PDF added to the dossier.";
      else status.textContent = "The PDF could not be added. Check the source list and limits.";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      picker.value = "";
      picker.disabled = false;
    }
  }}});
  return h("details", {}, h("summary", {}, "Extract text from a PDF"),
    h("div", {class: "stack"}, h("p", {class: "hint"}, "Uses the PDF text layer and preserves page locators. Scanned pages require text prepared outside ModelVerse."),
      h("label", {}, "PDF document", picker), status));
}

function vettedIntake(config, add) {
  const status = h("p", {class: "small-text", role: "status"});
  const picker = h("select", {disabled: true, on: {change: update}});
  const consent = h("input", {type: "checkbox", on: {change: update}});
  const retrieve = button("Retrieve source", async () => {
    const url = picker.value;
    if (!url || !consent.checked) return;
    picker.disabled = true;
    consent.disabled = true;
    retrieve.disabled = true;
    status.textContent = "Retrieving the selected source…";
    try {
      const result = await config.web({url, consent: true});
      const source = result.source || result;
      if (add(source)) status.textContent = source.extraction_note || "Source added to the dossier.";
      else status.textContent = "The source could not be added. Check the source list and limits.";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      picker.disabled = false;
      consent.disabled = false;
      update();
    }
  }, "small");
  function update() { retrieve.disabled = !picker.value || !consent.checked; }
  let fetched = false;
  const details = h("details", {on: {toggle: async () => {
    if (!details.open || fetched) return;
    fetched = true;
    try {
      const result = await config.webOptions();
      const entries = result.enabled === false ? [] : list(result.urls || result.sources || result);
      picker.replaceChildren(h("option", {value: ""}, "Choose a documented source"), ...entries
        .map((entry) => typeof entry === "string" ? {url: entry} : entry)
        .filter((entry) => typeof entry?.url === "string")
        .map((entry) => h("option", {value: entry.url}, entry.title || entry.url)));
      picker.disabled = picker.options.length < 2;
      status.textContent = picker.disabled ? "Vetted web retrieval is unavailable." : "";
    } catch (error) {
      fetched = false;
      status.textContent = error.message;
    }
    update();
  }}}, h("summary", {}, "Retrieve vetted web documents"),
  h("div", {class: "stack"}, h("p", {class: "hint"}, "The server retrieves only the listed documentation URLs."),
    h("label", {}, "Vetted document", picker), h("label", {class: "check"}, consent, "I authorize retrieval of the selected URL"),
    h("div", {}, retrieve), status));
  update();
  return details;
}

function payloadFrom(draft) {
  const constraints = [];
  for (const item of draft.constraints) {
    const metric = item.metric.trim();
    if (!metric && item.value === "" && !item.unit.trim()) continue;
    const value = Number(item.value);
    if (!metric || item.value === "" || !Number.isFinite(value)) throw new Error("Complete the metric and numeric value for each hard constraint.");
    constraints.push({metric, op: item.op, value, unit: item.unit.trim()});
  }
  const sources = [];
  for (const item of draft.sources) {
    const title = item.title.trim();
    const text = item.text.trim();
    if (!title && !text && (!item.access || item.access === "full")) continue;
    if (!title || (!text && (!item.access || item.access === "full"))) {
      throw new Error("Give each source a title and include text for full-text sources.");
    }
    sources.push({...item, title, text: item.text});
  }
  if (new TextEncoder().encode(sources.map((item) => item.text).join("")).length > 52000) {
    throw new Error("The dossier limit is 52,000 UTF-8 bytes. Shorten or remove a source.");
  }
  if (draft.mode !== "single" && draft.seats.length < 3) throw new Error("Select at least three seats for this mode.");
  if (draft.seats.length > 6) throw new Error("Select at most six seats.");
  const names = (value) => (Array.isArray(value) ? value : value.split("\n")).map((item) => item.trim()).filter(Boolean);
  return {
    title: draft.title.trim(), objective: draft.objective.trim(),
    ...Object.fromEntries(["domain", "target_users", "desired_output"]
      .filter((key) => draft[key] && String(draft[key]).trim()).map((key) => [key, draft[key]])),
    candidates: names(draft.candidates), rubric: names(draft.rubric), synthetic: Boolean(draft.synthetic),
    mode: draft.mode, seats: draft.mode === "single" ? draft.seats.slice(0, 1) : draft.seats,
    constraints, sources, consent: draft.consent, allow_unknown_cost: draft.allow_unknown_cost,
    max_calls: Number(draft.max_calls), max_seconds: Number(draft.max_seconds), max_tokens: Number(draft.max_tokens),
    max_total_tokens: Number(draft.max_total_tokens), spend_cap_credits: Number(draft.spend_cap_credits),
  };
}

function boundedNumber(label, draft, key, min, max) {
  return labelInput(label, draft, key, {type: "number", min, max, step: "1", required: true, inputmode: "numeric"});
}

function sourceDiscovery(search, add) {
  const resultList = h("div", {class: "stack", role: "status", "aria-live": "polite"});
  const query = h("input", {type: "search", maxlength: "180", placeholder: "Search publications by keyword or title",
    on: {keydown: (event) => {
      if (event.key === "Enter" && !send.disabled) {
        event.preventDefault();
        send.click();
      }
    }}});
  const send = button("Search Crossref", async () => {
    const value = query.value.trim();
    if (value.length < 3) {
      resultList.replaceChildren(empty("Enter at least three characters."));
      query.focus();
      return;
    }
    send.disabled = true;
    resultList.replaceChildren(empty("Searching Crossref…"));
    try {
      const result = await search(value);
      const records = list(result.sources);
      resultList.replaceChildren(...(records.length ? records.map((record) => h("article", {class: "route-row stack"},
        h("strong", {}, record.title),
        h("p", {class: "small-text muted"}, [record.publisher, record.publication_year, record.identifier].filter(Boolean).join(" · ")),
        h("div", {}, button("Add metadata", (event) => {
          if (add(record)) {
            event.currentTarget.textContent = "Added";
            event.currentTarget.disabled = true;
          }
        }, "small"))))
        : [empty("No bibliographic records matched this search.")]));
    } catch (error) {
      resultList.replaceChildren(empty(error.message));
    } finally {
      send.disabled = false;
    }
  }, "small");
  return h("details", {}, h("summary", {}, "Find publications with Crossref"),
    h("div", {class: "stack"}, h("p", {class: "hint"}, "Search sends only your query to Crossref. Results contain bibliographic metadata and do not provide full-text evidence."),
      h("label", {}, "Bibliographic query", query), h("div", {}, send), resultList));
}

export function newView(draft, routes, action, report, synthetic = false, search, intake = {}) {
  const hardConstraints = h("div", {class: "stack"});
  const evidenceSources = h("div", {class: "stack"});
  const seatOptions = h("div", {class: "stack"});
  const modeHint = h("p", {class: "hint"}, modes[draft.mode]?.[1]);
  const capHint = h("p", {class: "hint"});
  const availableRoutes = list(routes);
  const lineInput = (label, key) => {
    const values = {[key]: Array.isArray(draft[key]) ? draft[key].join("\n") : draft[key]};
    return labelInput(label, values, key, {maxlength: "1200", rows: "3", on: {input: () => {
      draft[key] = values[key];
    }}}, "textarea");
  };
  const modeSelect = selectInput("Run mode", draft, "mode", Object.fromEntries(Object.entries(modes).map(([key, def]) => [key, def[0]])), () => {
    modeHint.textContent = modes[draft.mode]?.[1] || "";
    updateSeats();
  });
  const addConstraint = button("Add hard constraint", () => {
    draft.constraints.push(blankConstraint());
    updateConstraints();
    hardConstraints.lastElementChild?.querySelector("input")?.focus();
  }, "small");
  const addSource = button("Add source", () => {
    draft.sources.push(blankSource());
    updateSources();
    evidenceSources.lastElementChild?.querySelector("summary")?.focus();
  }, "small");

  function updateConstraints() {
    hardConstraints.replaceChildren(...draft.constraints.map((constraint, index) =>
      constraintForm(constraint, () => {
        draft.constraints.splice(index, 1);
        updateConstraints();
        addConstraint.focus();
      })));
    addConstraint.disabled = draft.constraints.length >= 8;
    if (!draft.constraints.length) hardConstraints.append(empty("No hard constraints supplied."));
  }

  function updateSources() {
    evidenceSources.replaceChildren(...draft.sources.map((source, index) => sourceForm(source, index, () => {
      draft.sources.splice(index, 1);
      updateSources();
      addSource.focus();
    })));
    addSource.disabled = draft.sources.length >= limits.sourceCount;
    if (!draft.sources.length) evidenceSources.append(empty("Add evidence you want the council to assess."));
  }

  function updateSeats() {
    if (draft.mode === "single") draft.seats = draft.seats.slice(0, 1);
    seatOptions.replaceChildren(...availableRoutes.map((route) =>
      h("div", {class: "route-row"}, checkbox(h("span", {},
        h("strong", {}, route.id || "Model route"), " ", pill(route.status),
        h("br"), h("small", {}, `${words(route.model)} · ${keyName(route.cost_status || "Unknown")} cost status`)),
        draft.seats.includes(route.id), (checked) => {
          if (checked) {
            draft.seats = draft.mode === "single" ? [route.id] : [...new Set([...draft.seats, route.id])];
          } else {
            draft.seats = draft.seats.filter((id) => id !== route.id);
          }
          if (draft.mode === "single" && checked) {
            for (const input of seatOptions.querySelectorAll("input")) input.checked = input.dataset.slot === route.id;
          }
          updateCapHint();
        }, ["cost_policy", "unavailable", "disabled", "missing_key"].includes(route.status)))));
    [...seatOptions.querySelectorAll("input")].forEach((input, index) => { input.dataset.slot = availableRoutes[index].id; });
    if (!availableRoutes.length) seatOptions.append(empty("No configured model routes were returned. Inspect Connections before starting."));
    updateCapHint();
  }

  function updateCapHint() {
    const n = draft.seats.length;
    const description = n ? `${n} ${n === 1 ? "seat selected" : "seats selected"}.` : "No model seats selected.";
    capHint.textContent = `${description} Model attempts stop at the call cap.`;
  }

  updateConstraints();
  updateSources();
  updateSeats();

  const brief = panel(
    h("h2", {}, "Decision brief"),
    labelInput("Investigation title", draft, "title", {required: true, maxlength: "160", placeholder: "Name the decision"}),
    labelInput("Objective", draft, "objective", {required: true, minlength: "12", maxlength: "3500", placeholder: "What should the council decide? Include the criteria for a good answer."}, "textarea"),
    h("details", {}, h("summary", {}, "Audience and assessment criteria"), h("div", {class: "stack"},
      labelInput("Domain", draft, "domain", {maxlength: "150"}),
      labelInput("Target users", draft, "target_users", {maxlength: "500"}),
      labelInput("Desired output", draft, "desired_output", {maxlength: "500"}),
      lineInput("Assessment rubric (one criterion per line)", "rubric"),
      lineInput("Candidate names (one per line)", "candidates"))),
    h("div", {class: "section-head"}, h("h3", {}, "Hard constraints"), addConstraint),
    h("p", {class: "hint"}, "For auditable numeric constraints, include primary source lines in the form Candidate metric: value unit."), hardConstraints);
  function appendSource(record) {
    if (draft.sources.length >= limits.sourceCount) {
      report("Maximum source count reached. Remove a source before adding another.");
      return false;
    }
    if (draft.sources.some((source) => (source.identifier && source.identifier === record.identifier) ||
        (source.document_sha256 && source.document_sha256 === record.document_sha256))) {
      report("This source is already in the dossier.");
      return false;
    }
    draft.sources.push({...blankSource(), ...record});
    updateSources();
    return true;
  }
  const discovery = search ? sourceDiscovery(search, (record) => {
    const added = appendSource({...record, access: "metadata"});
    if (added) report("Publication metadata added.", false);
    return added;
  }) : null;
  const evidence = panel(h("div", {class: "section-head"}, h("h2", {}, "Source dossier"), addSource), discovery,
    intake.pdf ? pdfIntake(intake.pdf, appendSource) : null,
    intake.web ? vettedIntake(intake, appendSource) : null, evidenceSources);
  const policy = panel(h("h2", {}, "Execution policy"), modeSelect, modeHint,
    h("fieldset", {}, h("legend", {}, "Model seats"), seatOptions),
    capHint,
    h("div", {class: "columns"},
      boundedNumber("Attempt cap", draft, "max_calls", 1, 32),
      boundedNumber("Wall clock cap (seconds)", draft, "max_seconds", 15, 1200),
      boundedNumber("Completion tokens per call", draft, "max_tokens", 128, 4096),
      boundedNumber("Total token cap", draft, "max_total_tokens", 5000, 500000)),
    labelInput("Spend cap (provider credits)", draft, "spend_cap_credits", {type: "number", min: 0, max: 10, step: "0.000001", required: true}),
    h("p", {class: "hint"}, "Free-only is the default policy. The selected model routes receive the question and supplied evidence."),
    checkbox("Allow operator-authorized metered routes within the spend cap", draft.allow_unknown_cost, (checked) => { draft.allow_unknown_cost = checked; }),
    checkbox("I consent to remote inference for this dossier", draft.consent, (checked) => { draft.consent = checked; }));
  const submit = h("button", {class: "button primary", type: "submit"}, "Start investigation");
  const form = h("form", {class: "stack", on: {submit: (event) => {
    event.preventDefault();
    if (!draft.consent) return report("Confirm remote inference consent before starting.");
    if (!draft.seats.length) return report("Select at least one available model seat.");
    try {
      action(payloadFrom(draft), submit);
    } catch (error) {
      report(error.message);
    }
  }}},
  h("div", {class: "form-layout"},
    h("div", {class: "stack"}, brief, evidence), policy),
  h("div", {class: "form-actions"}, submit, h("a", {class: "button", href: "#/"}, "Back to investigations")));
  return [h("header", {class: "page-head"}, h("h1", {}, "New investigation"),
    h("p", {}, "Freeze the question, evidence, model seats and limits for this run."),
    synthetic ? h("p", {class: "callout"}, "Synthetic procurement dossier loaded. The reports, lab measurements and offers are fictional. Model calls are live when you start the run.") : null), form];
}
