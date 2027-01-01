import {h, list} from "./views.js";

const action = (label, href, className = "button") => h("a", {href, class: className}, label);

function evidenceSample(run) {
  const dispute = run?.artifacts?.verification?.measurement_disputes?.[0];
  const primary = dispute?.primary?.[0];
  const reports = list(dispute?.reports);
  const mentioned = new Set(reports.map((report) => report.source));
  const origins = list(run?.artifacts?.verification?.origins).filter((origin) =>
    mentioned.has(origin.source) && origin.status === "known");
  const shared = origins.length === reports.length && new Set(origins.map((origin) => origin.group)).size === 1;
  const report = reports[0];
  const selected = run?.decision?.selected;

  return h("section", {class: "evidence-sample", "aria-labelledby": "sample-title"},
    h("div", {class: "sample-heading"},
      h("div", {}, h("p", {class: "sample-caption"}, "Recorded synthetic investigation"),
        h("h2", {id: "sample-title"}, run?.title || "Procurement evidence")),
      h("span", {class: "sample-index", "aria-hidden": "true"}, "↳")),
    primary && report ? h("dl", {class: "sample-trace"},
      h("div", {class: "sample-secondary"},
        h("dt", {}, shared ? reports.length + " reports from one origin" : "Secondary reporting"),
        h("dd", {}, h("span", {}, report.value ?? "Unknown"), " jobs/hour")),
      h("div", {class: "sample-primary"},
        h("dt", {}, "Independent lab measurement"),
        h("dd", {}, h("span", {}, primary.value ?? "Unknown"), " jobs/hour")),
      h("div", {class: "sample-decision"},
        h("dt", {}, "Quorum decision"),
        h("dd", {}, selected || "Abstained")))
      : h("p", {class: "sample-empty"}, "Open the saved investigation to inspect reported values, lab measurements and the resulting decision."),
    action("Trace the evidence", "#/replay/evidence", "sample-link"));
}

export function landingView(replay) {
  return [
    h("section", {class: "welcome"},
      h("div", {class: "welcome-copy"},
        h("span", {class: "welcome-label"}, "Decision intelligence"),
        h("h1", {}, "Intelligence through disagreement"),
        h("p", {}, "Ask several models to reason independently. Trace where their evidence comes from, then make a decision you can revisit when the evidence changes."),
        h("div", {class: "row landing-actions"},
          action("Open recorded demo", "#/replay/evidence", "button primary"),
          action("Compare documents", "#/compare", "button"),
          action("Launch workspace", "#/")),
        h("p", {class: "small-text muted"}, "Replay requires no model credentials."),
        action("Try the synthetic dossier", "#/new/demo", "welcome-text-link")),
      evidenceSample(replay)),
    h("section", {class: "landing-steps", "aria-labelledby": "how-title"},
      h("div", {class: "landing-steps-head"}, h("h2", {id: "how-title"}, "From question to living decision"),
        action("View the source on GitHub", "https://github.com/PrathamKapoor/ModelVerse", "welcome-text-link")),
      h("ol", {},
        h("li", {}, h("strong", {}, "Collect independent arguments"), h("p", {}, "Freeze the question and corpus before the council opens. Review objections once all opening positions are saved.")),
        h("li", {}, h("strong", {}, "Follow the evidence"), h("p", {}, "Check exact passages, distinguish shared origins, and apply hard constraints even when the council agrees.")),
        h("li", {}, h("strong", {}, "Preserve the decision trail"), h("p", {}, "Review a specific version. Irys Blackboard keeps evidence and decisions inspectable when a new source changes the result.")))),
  ];
}
