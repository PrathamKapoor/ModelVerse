import { useMemo, useState } from "react";
import { Archive, FileText, GitBranch, Search } from "lucide-react";
import type { ReplayDataset, SourceRecord } from "../types/modelverse";
import { StatusPill } from "./StatusPill";
import { SourceDrawer } from "./SourceDrawer";

type ReplayTab = "claims" | "council" | "constraints" | "sources" | "timeline";

export function RecordedReplay({ data }: { data: ReplayDataset }) {
  const [activeVersion, setActiveVersion] = useState<number>(1);
  const [tab, setTab] = useState<ReplayTab>("claims");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [eventIdx, setEventIdx] = useState(0);
  const [drawerSource, setDrawerSource] = useState<SourceRecord | null>(null);
  const [drawerLocator, setDrawerLocator] = useState<string | null>(null);

  const current = useMemo(
    () => data.versions.find((v) => v.version === activeVersion) ?? data.versions[0],
    [data.versions, activeVersion]
  );

  const statuses = useMemo(
    () => Array.from(new Set(current.claims.map((c) => c.status))).sort(),
    [current.claims]
  );

  const filteredClaims = useMemo(() => {
    const q = query.trim().toLowerCase();
    return current.claims.filter((c) => {
      if (statusFilter && c.status !== statusFilter) return false;
      if (!q) return true;
      return (
        c.statement.toLowerCase().includes(q) ||
        c.id.toLowerCase().includes(q) ||
        c.links.some((l) => l.quote.toLowerCase().includes(q) || l.source.toLowerCase().includes(q))
      );
    });
  }, [current.claims, query, statusFilter]);

  const openSource = (sourceId: string, locator: string | null = null) => {
    const found = current.sources.find((s) => s.id === sourceId);
    if (found) {
      setDrawerSource(found);
      setDrawerLocator(locator);
    }
  };

  const activeEvent = current.events[Math.min(eventIdx, Math.max(0, current.events.length - 1))];

  return (
    <section className="band" id="replay" aria-labelledby="replay-heading">
      <div className="shell">
        <div className="section-header">
          <div>
            <span className="readonly-bar">
              <Archive size={14} aria-hidden="true" />
              <span>{data.label} · Read-only</span>
            </span>
            <h2 className="section-title" id="replay-heading" style={{ marginTop: 12 }}>
              {current.title}
            </h2>
            <p className="section-lead">
              Inspect the real captured dossier and its subsequent reopening without API keys or live inference.
              Stale approval attempts on the superseded version returned HTTP {data.proof.rejectedApprovals[0]}.
            </p>
          </div>
        </div>

        {/* Version comparison */}
        <div className="revision-grid" id="replay-revision">
          {data.versions.map((ver) => {
            const isActive = ver.version === activeVersion;
            return (
              <article key={ver.version} className={`rev-card${isActive ? " active" : ""}`}>
                <div className="rev-card-top">
                  <span className="mono-sm" style={{ fontWeight: 700 }}>
                    Version {ver.version} · {ver.version === 1 ? "Approved decision" : "Reopened decision"}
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
                    : "New primary lab replication (S4) measured Bram at 192 jobs/hr — below the 200 floor. Prior approval remains preserved."}
                </p>
                <div className="rev-meta">
                  Board {ver.irys.boardId.slice(0, 22)}… · rev {ver.irys.revision}
                  {ver.irys.binding ? ` (export rev ${ver.irys.exportRevision})` : ""}
                </div>
                <div style={{ paddingTop: 4 }}>
                  <button
                    type="button"
                    className={`btn btn-sm${isActive ? " btn-primary" : ""}`}
                    aria-pressed={isActive}
                    onClick={() => {
                      setActiveVersion(ver.version);
                      setEventIdx(0);
                    }}
                  >
                    <GitBranch size={14} aria-hidden="true" />
                    <span>{isActive ? `Inspecting v${ver.version}` : `Inspect v${ver.version}`}</span>
                  </button>
                </div>
              </article>
            );
          })}
        </div>

        {/* Section tabs */}
        <div className="replay-toolbar">
          <div className="seg-group" role="tablist" aria-label="Investigation sections">
            {(
              [
                ["claims", "Claims", "replay-claims"],
                ["council", "Council", "replay-council"],
                ["constraints", "Constraints", "replay-constraints"],
                ["sources", "Sources", "replay-sources"],
                ["timeline", "Timeline", "replay-timeline"],
              ] as const
            ).map(([key, label, domId]) => (
              <button
                key={key}
                id={domId}
                type="button"
                role="tab"
                className="seg-btn"
                aria-selected={tab === key}
                onClick={() => setTab(key)}
              >
                {label}
              </button>
            ))}
          </div>
          <span className="mono-sm">
            {current.council.length} seats · {current.sources.length} sources · {current.claims.length} claims
          </span>
        </div>

        <div className="workbench-surface" role="tabpanel">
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
                    value={statusFilter}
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
                (seat-2 and seat-3 share a model family in this captured run).
              </p>
              {current.council.map((member) => (
                <article key={member.seat} className="seat-card">
                  <div className="seat-head">
                    <div>
                      <strong style={{ fontFamily: "var(--mv-font-display)" }}>
                        {member.seat} · {member.role}
                      </strong>
                      <div className="mono-sm">
                        {member.provider}/{member.model} · masked alias {member.alias}
                      </div>
                    </div>
                    <StatusPill
                      status={member.position ? "selected" : "unknown"}
                      label={member.position ? `Position: ${member.position}` : "Abstained"}
                    />
                  </div>
                  <p style={{ margin: "6px 0", fontSize: "0.9rem" }}>
                    <strong>Opening:</strong> {member.reason}
                  </p>
                  {member.objection && (
                    <p style={{ margin: "6px 0", fontSize: "0.9rem" }}>
                      <strong>Anonymous objection:</strong> {member.objection}
                    </p>
                  )}
                  <p style={{ margin: "6px 0 0", fontSize: "0.9rem", color: "var(--mv-muted)" }}>
                    <strong>Revision ({member.revisionAction}):</strong> {member.revisionReason}
                  </p>
                </article>
              ))}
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
                        <div className="mono-sm">
                          {src.kind} · origin: {src.origin} · sha256 {src.hash.slice(0, 16)}…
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
                    {originInfo?.shared && (
                      <div className="mono-sm" style={{ color: "var(--mv-deep-violet)", fontWeight: 650 }}>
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
                  Event {eventIdx + 1} / {current.events.length}
                </label>
                <input
                  id="event-slider"
                  type="range"
                  min={0}
                  max={Math.max(0, current.events.length - 1)}
                  value={eventIdx}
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
                  <li key={ev.seq} className={idx === eventIdx ? "is-active" : undefined}>
                    <span className="mono-sm">{ev.time.slice(11, 19)}</span> [{ev.phase}] {ev.message}
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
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
