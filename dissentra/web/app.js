import {connectionsView, empty, evaluationView, h, historyView, keyName, list, panel, runHref, runView, sourceAnchor} from "./views.js";
import {newDraft, newView} from "./new.js";
import {compareView} from "./compare.js";
import {landingView} from "./landing.js";

const main = document.getElementById("main");
const banner = document.getElementById("banner");
const announcement = document.getElementById("run-announcement");
const breadcrumb = document.getElementById("breadcrumb");
const navigation = document.getElementById("navigation");
const navToggle = document.getElementById("nav-toggle");

let marker = 0;
let pollTimer;
let draft;
let draftKind;
let submission;
let bodyByRun = new Map();
const pollable = new Set(["queued", "running", "waiting", "created", "pending"]);

function feedback(message, error = true) {
  banner.replaceChildren(message ? h("p", {class: `notice${error ? " error" : ""}`}, message) : "");
}

function detailText(detail) {
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      const field = Array.isArray(item.loc) ? item.loc.slice(1).join(" / ") : undefined;
      return `${field ? field + ": " : ""}${item.msg || item.message || "Invalid value"}`;
    }).join(" ");
  }
  if (typeof detail === "string") return detail;
  return detail?.message || detail?.error;
}

async function api(path, options = {}) {
  const {data, headers, ...others} = options;
  const init = {credentials: "same-origin", cache: "no-store", ...others};
  if (data !== undefined) {
    init.method = init.method || "POST";
    init.body = JSON.stringify(data);
    init.headers = {"Content-Type": "application/json", ...headers};
  } else if (headers) {
    init.headers = headers;
  }
  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error("Could not reach the ModelVerse service.");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(detailText(payload.detail || payload.error || payload.message) || `Request failed (HTTP ${response.status}).`);
  }
  return payload;
}

function setNavigation(page, label) {
  breadcrumb.textContent = label;
  document.title = `${label} · ModelVerse`;
  for (const link of navigation.querySelectorAll("a[data-nav]")) {
    if (link.dataset.nav === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

function hideMobileNav() {
  navigation.classList.remove("open");
  navToggle.setAttribute("aria-expanded", "false");
}

navToggle.addEventListener("click", () => {
  const open = navigation.classList.toggle("open");
  navToggle.setAttribute("aria-expanded", String(open));
  if (open) navigation.querySelector("a")?.focus();
});
navigation.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !navigation.classList.contains("open")) return;
  hideMobileNav();
  navToggle.focus();
});
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  main.focus();
});

function busy(control, operation) {
  if (control) control.disabled = true;
  feedback("");
  return Promise.resolve().then(operation).catch((error) => feedback(error.message))
    .finally(() => { if (control) control.disabled = false; });
}

function goToRun(response) {
  const run = response.run || response;
  if (!run.id) throw new Error("The run was accepted but no run identifier was returned.");
  location.hash = runHref(run.id);
}

function submitDraft(data, control) {
  const digest = JSON.stringify(data);
  if (!submission || submission.digest !== digest) submission = {digest, id: crypto.randomUUID()};
  busy(control, async () => {
    const response = await api("/v1/runs", {data, headers: {"Idempotency-Key": submission.id}});
    draft = undefined;
    submission = undefined;
    goToRun(response);
  });
}

function unwrap(response) {
  return response.run || response;
}

function currentRunActions(id, pane, token) {
  const base = `/v1/runs/${encodeURIComponent(id)}`;
  const mutate = (suffix, data, control, message) => busy(control, async () => {
    clearTimeout(pollTimer);
    pollTimer = undefined;
    const response = await api(`${base}/${suffix}`, {data});
    if (marker !== token) return;
    if (suffix === "revise") {
      goToRun(response);
      return;
    }
    const next = unwrap(response);
    if (next.id) paintRun(next, pane, token);
    else await loadRun(id, pane, token);
    feedback(message, false);
  }).finally(() => {
    if (marker === token && !pollTimer) schedulePoll(id, pane, token, bodyByRun.get(id)?.status);
  });
  return {
    cancel: (event) => mutate("cancel", {}, event.currentTarget, "Cancellation requested."),
    resume: (event) => mutate("resume", {}, event.currentTarget, "Resume requested."),
    resumeAmended: (data, control) => mutate("resume", data, control, "Resume requested with amended limits."),
    review: (data, control) => mutate("review", data, control, "Human review recorded."),
    revise: (data, control) => mutate("revise", data, control, "New version created."),
  };
}

function rememberInteraction() {
  const details = Array.from(main.querySelectorAll("details[open]")).map((node) => {
    const text = node.querySelector("summary")?.textContent;
    return node.id || text;
  });
  const fields = new Map([...main.querySelectorAll("[data-preserve]")].map((node) => [node.dataset.preserve, node.value]));
  const focus = document.activeElement?.dataset?.preserve;
  return {details, fields, focus};
}

function restoreInteraction(interaction) {
  for (const node of main.querySelectorAll("details")) {
    const identity = node.id || node.querySelector("summary")?.textContent;
    if (interaction.details.includes(identity)) node.open = true;
  }
  for (const input of main.querySelectorAll("[data-preserve]")) {
    if (interaction.fields.has(input.dataset.preserve)) input.value = interaction.fields.get(input.dataset.preserve);
    if (input.dataset.preserve === interaction.focus) input.focus({preventScroll: true});
  }
}

function paintRun(run, pane, token) {
  if (marker !== token) return;
  const prior = bodyByRun.get(run.id);
  if (prior?.status !== run.status || prior?.phase !== run.phase) {
    announcement.textContent = `Run ${keyName(run.status)}. Phase ${keyName(run.phase)}.`;
  }
  if (JSON.stringify(prior) !== JSON.stringify(run) || !main.querySelector(".run-header")) {
    const interaction = rememberInteraction();
    main.replaceChildren(...runView(run, pane, currentRunActions(run.id, pane, token)));
    restoreInteraction(interaction);
    bodyByRun = new Map([[run.id, run]]);
  }
  schedulePoll(run.id, pane, token, run.status);
}

function schedulePoll(id, pane, token, status) {
  clearTimeout(pollTimer);
  pollTimer = undefined;
  if (!pollable.has(status) || marker !== token) return;
  pollTimer = setTimeout(async () => {
    pollTimer = undefined;
    try {
      await loadRun(id, pane, token);
    } catch (error) {
      if (token === marker) {
        feedback(error.message);
        schedulePoll(id, pane, token, bodyByRun.get(id)?.status);
      }
    }
  }, 2200);
}

async function loadRun(id, pane, token) {
  const response = await api(`/v1/runs/${encodeURIComponent(id)}`);
  paintRun(unwrap(response), pane, token);
}

async function loadReplay(version, pane, target, token) {
  const recorded = unwrap(await api("/v1/replay?version=" + version));
  if (marker !== token) return;
  main.replaceChildren(...runView({...recorded, replay: true, replayVersion: version}, pane, {}));
  revealLinkedSource(pane, target);
}

function revealLinkedSource(pane, target) {
  if (pane !== "evidence" || !target) return;
  const source = document.getElementById(sourceAnchor(decodeURIComponent(target)));
  if (source) {
    source.open = true;
    source.querySelector("summary")?.focus();
  }
}

function defaultSeats(routes) {
  const preferred = ["nim_2", "nim_3", "nim_4"];
  const configured = (record) => !["unavailable", "disabled", "missing", "missing_key"].includes(String(record.status).toLowerCase());
  return [...preferred.map((id) => routes.find((route) => route.id === id)).filter(Boolean),
    ...routes.filter((route) => !preferred.includes(route.id) && String(route.cost_status || "").toLowerCase() === "free")]
    .filter(configured).slice(0, 3).map((route) => route.id);
}

async function loadCreation(kind, token) {
  const synthetic = kind === "demo";
  const [status, example] = await Promise.allSettled([
    api("/v1/connections"),
    synthetic && (!draft || draftKind !== "demo") ? api("/v1/demo") : Promise.resolve(null),
  ]);
  if (token !== marker) return;
  if (example.status === "rejected") throw example.reason;
  if (!draft || draftKind !== kind) {
    const candidate = example.value?.run || example.value?.input || example.value || {};
    draft = newDraft({...candidate, consent: false});
    if (candidate.sources) draft.sources = candidate.sources.map((source) => ({access: "full", ...source}));
    draftKind = kind;
  }
  const routes = status.status === "fulfilled" ? list(status.value.routes) : [];
  if (!draft.seats.length) draft.seats = defaultSeats(routes);
  main.replaceChildren(...newView(draft, routes, submitDraft, feedback, synthetic,
    (query) => api("/v1/research/search", {data: {query, consent: true}}), {
      pdf: (data) => api("/v1/sources/pdf", {data}),
      web: (data) => api("/v1/sources/web", {data}),
      webOptions: () => api("/v1/sources/web"),
    }));
  if (status.status === "rejected") feedback(status.reason.message);
}

function testResult(result) {
  const status = result?.status || result?.state || (result?.ok === true ? "succeeded" : "unverified");
  const identity = result?.effective_model || result?.model;
  const detail = detailText(result?.error || result?.detail);
  return `Connection test: ${keyName(status)}.${identity ? ` Effective model ${identity}.` : ""}${detail ? ` ${detail}` : ""}`;
}

async function renderConnections(token) {
  const [data, runtime] = await Promise.all([
    api("/v1/connections"),
    api("/v1/runtime/routes").catch(() => null),
  ]);
  if (marker !== token) return;
  main.replaceChildren(...connectionsView(data, {test: (id, request, control) => busy(control, async () => {
    const result = await api(`/v1/connections/${encodeURIComponent(id)}/test`, {data: request});
    if (marker !== token) return;
    await renderConnections(token);
    feedback(testResult(result), ["failed", "blocked", "unavailable", "error"].includes(result?.status));
  })}, runtime));
}

async function dispatchRoute(focus = false) {
  const token = ++marker;
  clearTimeout(pollTimer);
  pollTimer = undefined;
  hideMobileNav();
  feedback("");
  announcement.textContent = "";
  main.replaceChildren(h("p", {class: "loading", role: "status"}, "Loading…"));
  if (focus) main.focus({preventScroll: true});
  const paths = location.hash.slice(1).split("/").filter(Boolean);
  try {
    switch (paths[0] || (location.hash ? "" : "welcome")) {
      case "welcome": {
        setNavigation("landing", "Start here");
        const landing = landingView();
        main.replaceChildren(...landing);
        try {
          const replay = unwrap(await api("/v1/replay"));
          if (token === marker && !landing[0].contains(document.activeElement)) {
            landing[0].querySelector(".evidence-sample")?.replaceWith(landingView(replay)[0].querySelector(".evidence-sample"));
          }
        } catch {
          // The rest of the workspace remains available when replay capture is absent.
        }
        break;
      }
      case "replay": {
        setNavigation("replay", "Recorded demo");
        const version = paths[1] === "2" ? 2 : 1;
        const first = version === 2 ? 2 : 1;
        await loadReplay(version, paths[first] || "overview", paths[first + 1], token);
        break;
      }
      case "": {
        setNavigation("history", "Investigations");
        const response = await api("/v1/runs");
        if (token === marker) main.replaceChildren(...historyView(response.runs));
        break;
      }
      case "new": {
        setNavigation("history", "New investigation");
        await loadCreation(paths[1] === "demo" ? "demo" : "blank", token);
        break;
      }
      case "compare": {
        setNavigation("compare", "Compare documents");
        const conn = await api("/v1/connections").catch(() => ({routes: []}));
        if (token === marker) {
          main.replaceChildren(...compareView({
            importPdf: (data) => api("/v1/sources/pdf", {data}),
            submitRun: submitDraft,
            feedback,
            routes: list(conn.routes),
          }));
        }
        break;
      }
      case "run": {
        setNavigation("history", "Investigation");
        if (!paths[1]) throw new Error("Choose an investigation from the workspace.");
        await loadRun(decodeURIComponent(paths[1]), paths[2] || "overview", token);
        if (marker === token) revealLinkedSource(paths[2], paths[3]);
        break;
      }
      case "connections": {
        setNavigation("connections", "Connections");
        await renderConnections(token);
        break;
      }
      case "evaluation": {
        setNavigation("evaluation", "Evaluation");
        const response = await api("/v1/evaluation");
        if (token === marker) main.replaceChildren(...evaluationView(response));
        break;
      }
      default:
        setNavigation("", "Page unavailable");
        throw new Error("This workspace page does not exist.");
    }
  } catch (error) {
    if (token !== marker) return;
    main.replaceChildren(panel(h("h1", {}, "Page unavailable"), empty(error.message),
      h("div", {class: "row"}, h("button", {class: "button", on: {click: () => dispatchRoute(true)}}, "Retry"),
        h("a", {class: "button", href: "#/"}, "Investigations"))));
  }
}

window.addEventListener("hashchange", () => dispatchRoute(true));
dispatchRoute();
