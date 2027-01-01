import { useEffect, useMemo, useRef, useState } from "react";
import { Archive, Check, Copy, FileText, GitBranch, Search } from "lucide-react";
import type { ReplayDataset, SourceRecord } from "../types/modelverse";
import { StatusPill } from "./StatusPill";
import { SourceDrawer } from "./SourceDrawer";

type ReplayTab = "claims" | "council" | "constraints" | "sources" | "timeline";

const HASH_TO_TAB: Record<string, ReplayTab> = {
  "#replay-claims": "claims",
  "#replay-council": "council",
  "#replay-constraints": "constraints",
  "#replay-sources": "sources",
  "#replay-timeline": "timeline",
};

function tabFromHash(): ReplayTab | null {
  if (typeof window === "undefined") return null;
  return HASH_TO_TAB[window.location.hash] ?? null;
}

function CopyableId({ value, prefix }: { value: string; prefix: string }) {
  const [copied, setCopied] = useState(false);
  const short = value.length > 20 ? `${value.slice(0, 10)}…${value.slice(-6)}` : value;
  const onCopy = () => {
    navigator.clipboard?.writeText(value).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }).catch(() => {});
  };
  return (
    <span className="rev-meta">
      <span title={value}>
        {prefix}: <code>{short}</code>
      </span>
      <button
        type="button"
        className="copy-id-btn"
        onClick={onCopy}
        aria-label={`Copy full ${prefix} ${value}`}
      >
        {copied ? <Check size={11} aria-hidden="true" /> : <Copy size={11} aria-hidden="true" />}
        <span>{copied ? "Copied" : "Copy"}</span>
      </button>
    </span>
  );
}

export function RecordedReplay({
  data,
  activeVersion: controlledVersion,
  onToggleVersion,
}: {
  data: ReplayDataset;
  activeVersion?: 1 | 2;
  onToggleVersion?: (ver: 1 | 2) => void;
}) {
  const [localVersion, setLocalVersion] = useState<number>(1);
  const activeVersion = controlledVersion ?? localVersion;
  // F10: Derive selected tab from URL hash and sync with hashchange / popstate!
  const [tab, setTab] = useState<ReplayTab>(() => tabFromHash() ?? "constraints");
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [eventIdx, setEventIdx] = useState(0);
  const [drawerSource, setDrawerSource] = useState<SourceRecord | null>(null);
  const [drawerLocator, setDrawerLocator] = useState<string | null>(null);

  useEffect(() => {
    const sync = () => {
      const next = tabFromHash();
      if (next) setTab(next);
    };
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);

  const selectTab = (next: ReplayTab, domId: string) => {
    setTab(next);
    if (typeof window !== "undefined" && window.location.hash !== `#${domId}`) {
      window.history.pushState(null, "", `#${domId}`);
    }
  };

  const current = useMemo(
    () => data.versions.find((v) => v.version === activeVersion) ?? data.versions[0],
    [data.versions, activeVersion]
  );

  const statuses = useMemo(
    () => Array.from(new Set(current.claims.map((c) => c.status))).sort(),
    [current.claims]
  );

  // F09: Atomic validation ensures switching versions never leaves a stale filter hiding claims
  const effectiveStatusFilter = statusFilter && statuses.includes(statusFilter) ? statusFilter : "";

  const switchVersion = (ver: number) => {
    setLocalVersion(ver);
    onToggleVersion?.(ver === 2 ? 2 : 1);
    setEventIdx(0);
    const nextRun = data.versions.find((v) => v.version === ver);
    if (nextRun && statusFilter && !nextRun.claims.some((c) => c.status === statusFilter)) {
      setStatusFilter("");
    }
  };

  const filteredClaims = useMemo(() => {
    const q = query.trim().toLowerCase();
    return current.claims.filter((c) => {
      if (effectiveStatusFilter && c.status !== effectiveStatusFilter) return false;
      if (!q) return true;
      return (
        c.statement.toLowerCase().includes(q) ||
        c.id.toLowerCase().includes(q) ||
        c.links.some((l) => l.quote.toLowerCase().includes(q) || l.source.toLowerCase().includes(q))
      );
    });
  }, [current.claims, query, effectiveStatusFilter]);

  const openSource = (sourceId: string, locator: string | null = null) => {
    const found = current.sources.find((s) => s.id === sourceId);
    if (found) {
      setDrawerSource(found);
      setDrawerLocator(locator);
    }
  };

  useEffect(() => {
    setEventIdx((prev) => Math.min(prev, Math.max(0, current.events.length - 1)));
  }, [activeVersion, current.events.length]);

  const activeEvent = current.events[Math.min(eventIdx, Math.max(0, current.events.length - 1))];

  const downloadBlob = (content: string, mime: string, filename: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const exportJson = () => {
    const payload = {
      export_kind: "derived_public_replay_report",
      synthetic: true,
      read_only: true,
      note: "Sanitized derived replay report from validated live capture. Not a full canonical Irys Blackboard packet.",
      version: current.version,
      run_id: current.id,
      parent_id: current.parentId,
      superseded_by: current.supersededBy,
      verdict: current.verdict,
      selected: current.selected,
      dossier_digest: current.digest,
      review: current.review,
      irys: current.irys,
      constraints: current.constraints,
      claims: current.claims,
      sources: current.sources.map((s) => ({
        id: s.id, title: s.title, kind: s.kind, origin: s.origin, sha256: s.hash,
      })),
    };
    downloadBlob(JSON.stringify(payload, null, 2) + "\n", "application/json", `modelverse-replay-v${current.version}.json`);
  };

  const exportMemo = () => {
    const lines = [
      `# ModelVerse Recorded Replay Memo — Version ${current.version}`,
      "",
      `- **Scope:** Derived public replay report (recorded synthetic procurement; zero live inference)`,
      `- **Run ID:** \`${current.id}\``,
      `- **Verdict:** \`${current.verdict}\``,
      `- **Selected:** ${current.selected ?? "None (abstained/blocked)"}`,
      `- **Dossier Digest:** \`${current.digest}\``,
      `- **Irys Blackboard:** \`${current.irys.boardId}\` · revision \`${current.irys.revision}\` · packet \`${current.irys.packetId}\``,
      `- **Human Review:** ${current.review ? `${current.review.decision} (${current.review.time})` : "None on this version"}`,
      "",
      "## Hard Constraints",
      ...current.constraints.map((c) => {
        const ev = c.evidence[0];
        return `- ${c.candidate} · ${c.metric}: ${ev?.value ?? "unknown"} (${c.op} ${c.limit} ${c.unit}) — **${c.status}** [${ev ? `${ev.source} ${ev.locator}` : "n/a"}]`;
      }),
      "",
      "## Sources",
      ...current.sources.map((s) => `- **${s.id}**: ${s.title} (${s.kind}, origin: ${s.origin || "unknown"}, sha256: \`${s.hash.slice(0, 12)}...\`)`),
      "",
      "> Note: Verify full original dossier packets locally via `/v1/replay/export`.",
    ];
    downloadBlob(lines.join("\n") + "\n", "text/markdown;charset=utf-8", `modelverse-replay-v${current.version}-memo.md`);
  };

  return (
    <section className="replay-band" id="replay" aria-labelledby="replay-heading">
      <span className="readonly-bar">
        <Archive size={13} aria-hidden="true" />
        <span>{data.label} · Read-only</span>
      </span>
      <h2 className="section-title" id="replay-heading" style={{ marginTop: 12 }}>
        {current.title}
      </h2>
      <p className="section-lead">
        Inspect the captured dossier and its subsequent reopening with zero API keys or live inference.
        Stale approval attempts on the superseded version returned HTTP {data.proof.rejectedApprovals[0]}.
      </p>

      {/* Version comparison with copyable abbreviated IDs (V10) */}
      <div className="revision-grid" id="replay-revision">
        {data.versions.map((ver) => {
          const isActive = ver.version === activeVersion;
          return (
            <article key={ver.version} className={`rev-card${isActive ? " active" : ""}`}>
              <div className="rev-card-top">
                <span className="mono-sm" style={{ fontWeight: 700 }}>
                  Version {ver.version} · {ver.version === 1 ? "Historic approval" : "Reopened decision"}
                </span>
                <StatusPill status={ver.verdict} />
              </div>
              <h3>
                {ver.version === 1
                  ? `${ver.selected ?? "Unselected"} selected`
                  : "Version 2 · Blocked"}
              </h3>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--mv-muted)" }}>
                {ver.version === 1
                  ? "Bram met cost (1,120 USD) and throughput (212 jobs/hr). Approved at Irys revision 67, then reopened at revision 68."
                  : "New primary replication (S4) measured Bram at 192 jobs/hr — below the 200 floor. Prior approval remains intact."}
              </p>
              <CopyableId value={ver.irys.boardId} prefix="Board" />
              <CopyableId value={ver.irys.packetId} prefix="Packet" />
              <div style={{ paddingTop: 6 }}>
                <button
                  type="button"
                  className={`btn btn-sm${isActive ? " btn-primary" : ""}`}
                  aria-pressed={isActive}
                  onClick={() => switchVersion(ver.version)}
                >
                  <GitBranch size={14} aria-hidden="true" />
                  <span>{isActive ? `Inspecting v${ver.version}` : `Inspect v${ver.version}`}</span>
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Section tabs (hash-synced F10 + WAI-ARIA roving tabIndex & Arrow/Home/End U-R5-05) */}
      <div className="replay-toolbar">
        <div
          className="seg-group"
          role="tablist"
          aria-label="Investigation sections"
          onKeyDown={(e) => {
            const tabs: readonly [ReplayTab, string, string][] = [
              ["constraints", "Constraints", "replay-constraints"],
              ["claims", "Claims", "replay-claims"],
              ["council", "Council", "replay-council"],
              ["sources", "Sources", "replay-sources"],
              ["timeline", "Timeline", "replay-timeline"],
            ];
            const idx = tabs.findIndex(([k]) => k === tab);
            let next = -1;
            if (e.key === "ArrowRight") next = (idx + 1) % tabs.length;
            else if (e.key === "ArrowLeft") next = (idx - 1 + tabs.length) % tabs.length;
            else if (e.key === "Home") next = 0;
            else if (e.key === "End") next = tabs.length - 1;
            if (next >= 0) {
              e.preventDefault();
              selectTab(tabs[next][0], tabs[next][2]);
              tabRefs.current[next]?.focus();
            }
          }}
        >
          {(
            [
              ["constraints", "Constraints", "replay-constraints"],
              ["claims", "Claims", "replay-claims"],
              ["council", "Council", "replay-council"],
              ["sources", "Sources", "replay-sources"],
              ["timeline", "Timeline", "replay-timeline"],
            ] as const
          ).map(([key, label, domId], idx) => (
            <button
              key={key}
              ref={(el) => { tabRefs.current[idx] = el; }}
              id={domId}
              type="button"
              role="tab"
              className="seg-btn"
              aria-selected={tab === key}
              aria-controls="replay-tabpanel"
              tabIndex={tab === key ? 0 : -1}
              onClick={() => selectTab(key, domId)}
            >
              {label}
            </button>
          ))}
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
          <span className="mono-sm">
            {current.council.length} seats · {current.sources.length} sources · {current.claims.length} claims
          </span>
          <button type="button" className="btn btn-sm" onClick={exportJson}>
            Export v{current.version} JSON
          </button>
          <button type="button" className="btn btn-sm" onClick={exportMemo}>
            Export v{current.version} Memo
          </button>
        </div>
      </div>

      <div
        id="replay-tabpanel"
        className="workbench-surface"
        role="tabpanel"
        aria-labelledby={`replay-${tab}`}
      >
        {tab === "claims" && (
          <div>
            <div className="filter-row">
              <div className="field">
                <label htmlFor="claim-search">Search claims or quotes</label>
                <input
                  id="claim-search"
                  type="search"
                  placeholder="Try throughput or Bram"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>
              <div className="field" style={{ maxWidth: 220 }}>
                <label htmlFor="claim-status">Finding status</label>
                <select
                  id="claim-status"
                  value={effectiveStatusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="">All statuses</option>
                  {statuses.map((s) => (
                    <option key={s} value={s}>
                      {s.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <p className="mono-sm" role="status" style={{ marginTop: 0 }}>
              Showing {filteredClaims.length} of {current.claims.length} recorded claims
            </p>

            {filteredClaims.length === 0 ? (
              <p style={{ color: "var(--mv-muted)" }}>
                <Search size={15} aria-hidden="true" style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
                No claims match this filter.
              </p>
            ) : (
              filteredClaims.map((claim) => (
                <details key={claim.id} className="claim-card">
                  <summary>
                    <span className="claim-id">{claim.id}</span>
                    <span style={{ fontWeight: 550 }}>{claim.statement}</span>
                    <StatusPill status={claim.status} />
                  </summary>
                  <div className="claim-body">
                    <p className="mono-sm" style={{ marginTop: 0 }}>
                      Known origins: {claim.known_roots.length ? claim.known_roots.join(", ") : "None recorded"}
                    </p>
                    {claim.links.map((link, idx) => (
                      <div key={`${claim.id}-${idx}`} style={{ marginBottom: 10 }}>
                        <button
                          type="button"
                          className="source-chip"
                          onClick={() => openSource(link.source, link.locator)}
                        >
                          <FileText size={12} aria-hidden="true" />
                          <span>
                            {link.source} · {link.locator}
                          </span>
                        </button>
                        <blockquote className="quote-box">{link.quote}</blockquote>
                        <div className="mono-sm">
                          Integrity: {link.integrity} · Semantic: {link.semantic} — {link.reason}
                        </div>
                      </div>
                    ))}
                  </div>
                </details>
              ))
            )}
          </div>
        )}

        {tab === "council" && (
          <div className="council-list">
            <p className="mono-sm" style={{ margin: 0 }}>
              {current.council.length} recorded seats across{" "}
              {new Set(current.council.map((c) => `${c.provider}/${c.model}`)).size} distinct model identities
              (shared model family warning disclosed — duplicate seats do not count as independent majorities).
            </p>
            <div className="table-scroll">
              <table className="data-table council-debate-table">
                <caption className="sr-only">Structured three-column council debate comparison</caption>
                <thead>
                  <tr>
                    <th scope="col">Seat &amp; Opening Position</th>
                    <th scope="col">Anonymous Peer Objection</th>
                    <th scope="col">Revision &amp; Retained Dissent</th>
                  </tr>
                </thead>
                <tbody>
                  {current.council.map((member) => (
                    <tr key={member.seat}>
                      <td>
                        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8, marginBottom: 4 }}>
                          <strong style={{ fontFamily: "var(--mv-font-display)" }}>
                            {member.seat} · {member.role}
                          </strong>
                          <StatusPill
                            status={member.position ? "selected" : "unknown"}
                            label={member.position ? member.position : "Abstained"}
                          />
                        </div>
                        <div className="mono-sm" style={{ marginBottom: 6 }}>
                          {member.provider}/{member.model} · alias {member.alias}
                        </div>
                        <p style={{ margin: 0, fontSize: "0.88rem" }}>{member.reason}</p>
                      </td>
                      <td>
                        <p style={{ margin: 0, fontSize: "0.88rem", color: member.objection ? "var(--mv-ink)" : "var(--mv-muted)" }}>
                          {member.objection || "No objection recorded."}
                        </p>
                      </td>
                      <td>
                        <span className="mono-sm" style={{ fontWeight: 700, display: "block", marginBottom: 4 }}>
                          Action: {member.revisionAction}
                        </span>
                        <p style={{ margin: 0, fontSize: "0.88rem", color: "var(--mv-muted)" }}>
                          {member.revisionReason}
                        </p>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "constraints" && (
          <div className="table-scroll">
            <table className="data-table">
              <caption className="sr-only">Hard requirement checks for version {current.version}</caption>
              <thead>
                <tr>
                  <th scope="col">Candidate</th>
                  <th scope="col">Metric</th>
                  <th scope="col">Limit</th>
                  <th scope="col">Measured</th>
                  <th scope="col">Status</th>
                  <th scope="col">Source</th>
                </tr>
              </thead>
              <tbody>
                {current.constraints.map((rule, idx) => (
                  <tr key={`${rule.candidate}-${rule.metric}-${idx}`}>
                    <td style={{ fontWeight: 650 }}>{rule.candidate}</td>
                    <td>{rule.metric}</td>
                    <td className="mono-sm">
                      {rule.op} {rule.limit} {rule.unit}
                    </td>
                    <td className="mono-sm">
                      {rule.evidence.map((e) => e.value).join(" / ") || "Unresolved"}
                    </td>
                    <td>
                      <StatusPill status={rule.status} />
                    </td>
                    <td>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                        {rule.evidence.map((e, i) => (
                          <button
                            key={i}
                            type="button"
                            className="source-chip"
                            onClick={() => openSource(e.source, e.locator)}
                          >
                            {e.source} · {e.locator}
                          </button>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "sources" && (
          <div className="council-list">
            {current.sources.map((src) => {
              const originInfo = current.origins.find((o) => o.source === src.id);
              return (
                <article key={src.id} className="seat-card">
                  <div className="seat-head">
                    <div>
                      <strong style={{ fontFamily: "var(--mv-font-display)" }}>
                        {src.id} · {src.title}
                      </strong>
                      <div style={{ marginTop: 4 }}>
                        <CopyableId value={src.hash} prefix="SHA-256" />
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => openSource(src.id, null)}
                    >
                      Open passages
                    </button>
                  </div>
                  <div className="mono-sm">
                    {src.kind} · origin: {src.origin}
                  </div>
                  {originInfo?.shared && (
                    <div className="mono-sm" style={{ color: "var(--mv-deep-violet)", fontWeight: 650, marginTop: 4 }}>
                      Shared origin group detected — counted once toward corroboration.
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}

        {tab === "timeline" && (
          <div>
            <div className="timeline-scrub">
              <label htmlFor="event-slider" style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                Event {Math.min(eventIdx, Math.max(0, current.events.length - 1)) + 1} / {current.events.length}
              </label>
              <input
                id="event-slider"
                type="range"
                min={0}
                max={Math.max(0, current.events.length - 1)}
                value={Math.min(eventIdx, Math.max(0, current.events.length - 1))}
                onChange={(e) => setEventIdx(Number(e.target.value))}
              />
            </div>
            {activeEvent && (
              <div className="event-highlight">
                <div className="mono-sm" style={{ color: "var(--mv-ink)", fontWeight: 700 }}>
                  #{activeEvent.seq} · {activeEvent.time.slice(11, 19)} UTC · {activeEvent.phase}
                </div>
                <p style={{ margin: "4px 0 0", fontWeight: 550 }}>{activeEvent.message}</p>
              </div>
            )}
            <ol className="event-list">
              {current.events.map((ev, idx) => (
                <li key={ev.seq} className={idx === Math.min(eventIdx, Math.max(0, current.events.length - 1)) ? "is-active" : undefined}>
                  <span className="mono-sm">{ev.time.slice(11, 19)}</span> [{ev.phase}] {ev.message}
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>

      <SourceDrawer
        source={drawerSource}
        targetLocator={drawerLocator}
        onClose={() => {
          setDrawerSource(null);
          setDrawerLocator(null);
        }}
      />
    </section>
  );
}
