import { useState } from "react";
import { Check, Copy, GitMerge, List, Network } from "lucide-react";
import type { SourceRecord } from "../types/modelverse";

interface Props {
  sources: SourceRecord[];
  onInspectSource: (sourceId: string) => void;
}

const NODE_META: Record<string, { x: number; y: number; tag: string; role: string; value: string; tone: "violet" | "ok" | "bad" }> = {
  S1: { x: 118, y: 74, tag: "Secondary report", role: "Cites OmniScale Q3", value: "224 jobs/hr", tone: "violet" },
  S2: { x: 118, y: 170, tag: "Secondary report", role: "Cites OmniScale Q3", value: "224 jobs/hr", tone: "violet" },
  S3: { x: 118, y: 262, tag: "Primary lab", role: "Independent Lab R-09", value: "178 / 212 jobs/hr", tone: "ok" },
  S4: { x: 560, y: 256, tag: "Primary re-test", role: "Contradicts Bram v1", value: "192 jobs/hr (< 200)", tone: "bad" },
};

export function EvidenceOriginGraph({ sources, onInspectSource }: Props) {
  const [selectedId, setSelectedId] = useState<string>("S1");
  const [viewMode, setViewMode] = useState<"graph" | "list">("graph");
  const [copiedHash, setCopiedHash] = useState(false);

  const byId = Object.fromEntries(sources.map((s) => [s.id, s]));
  const hasS4 = Boolean(byId.S4);
  const selectedSource = byId[selectedId] ?? sources[0];
  const nodeIds = hasS4 ? ["S1", "S2", "S3", "S4"] : ["S1", "S2", "S3"];
  const independentRoots = hasS4 ? 3 : 2;

  const copyHash = (hash: string) => {
    navigator.clipboard?.writeText(hash).then(() => {
      setCopiedHash(true);
      window.setTimeout(() => setCopiedHash(false), 1600);
    }).catch(() => {});
  };

  return (
    <div className="origin-graph-card" aria-labelledby="origin-graph-title">
      <div className="origin-graph-head">
        <div>
          <span className="proof-label" style={{ color: "var(--mv-deep-violet)" }}>
            Evidence Origin Graph · {nodeIds.length} sources → {independentRoots} independent roots
          </span>
          <h3 id="origin-graph-title" className="origin-graph-title">
            Duplicate reports collapse before Quorum counts corroboration.
          </h3>
        </div>
        <div className="origin-toggle-group" role="group" aria-label="Evidence origin view format">
          <button
            type="button"
            className={`btn btn-sm${viewMode === "graph" ? " btn-primary" : ""}`}
            aria-pressed={viewMode === "graph"}
            onClick={() => setViewMode("graph")}
          >
            <Network size={14} aria-hidden="true" />
            <span>Graph</span>
          </button>
          <button
            type="button"
            className={`btn btn-sm${viewMode === "list" ? " btn-primary" : ""}`}
            aria-pressed={viewMode === "list"}
            onClick={() => setViewMode("list")}
          >
            <List size={14} aria-hidden="true" />
            <span>List</span>
          </button>
        </div>
      </div>

      {viewMode === "graph" ? (
        <div className="origin-graph-grid">
          <div className="origin-svg-wrap">
            <svg
              viewBox="0 0 820 326"
              className="origin-svg"
              role="img"
              aria-labelledby="eog-svg-title eog-svg-desc"
              focusable="false"
            >
              <title id="eog-svg-title">Evidence origin deduplication graph</title>
              <desc id="eog-svg-desc">
                Sources S1 and S2 both merge into one shared OmniScale Bulletin Q3 origin node before reaching the Quorum gate. Source S3 is an independent primary lab. Source S4 introduces contradicting primary evidence below the 200 jobs per hour floor.
              </desc>
              {/* Architectural background datum lines */}
              <line x1="28" y1="36" x2="792" y2="36" stroke="#b4b4b4" strokeWidth="1" strokeDasharray="3 4" />
              <text x="32" y="26" className="svg-kicker">SOURCES</text>
              <text x="330" y="26" className="svg-kicker">INDEPENDENT ROOTS</text>
              <text x="640" y="26" className="svg-kicker">QUORUM GATE</text>

              {/* Edges: S1/S2 -> Shared OmniScale Root -> Gate */}
              <path
                d="M 228 74 C 282 74, 286 122, 336 122"
                fill="none"
                stroke={selectedId === "S1" ? "#5938a6" : "#7350c2"}
                strokeWidth={selectedId === "S1" ? 2.6 : 1.75}
                className="eog-edge"
              />
              <path
                d="M 228 170 C 282 170, 286 122, 336 122"
                fill="none"
                stroke={selectedId === "S2" ? "#5938a6" : "#7350c2"}
                strokeWidth={selectedId === "S2" ? 2.6 : 1.75}
                className="eog-edge"
              />
              <path
                d="M 548 122 C 600 122, 606 146, 650 146"
                fill="none"
                stroke="#7350c2"
                strokeWidth="2"
              />
              {/* Edge: S3 -> Gate */}
              <path
                d="M 228 262 C 410 262, 570 198, 650 176"
                fill="none"
                stroke={selectedId === "S3" ? "#17634d" : "#2f7a62"}
                strokeWidth={selectedId === "S3" ? 2.6 : 1.75}
                className="eog-edge"
              />
              {/* Edge: S4 contradiction -> Gate */}
              <path
                d="M 622 256 C 676 256, 696 226, 712 204"
                fill="none"
                stroke="#a22940"
                strokeWidth={selectedId === "S4" ? 2.8 : 1.9}
                strokeDasharray="6 4"
                className="eog-edge"
              />

              {/* Shared Root Cluster Node */}
              <rect x="336" y="84" width="212" height="76" rx="6" fill="#dcd0ff" stroke="#5938a6" strokeWidth="1.5" />
              <text x="352" y="110" className="svg-node-kicker" fill="#362f4b">1× SHARED ORIGIN</text>
              <text x="352" y="131" className="svg-node-title" fill="#171717">OmniScale Bulletin Q3</text>
              <text x="352" y="149" className="svg-node-sub" fill="#362f4b">Counted once · not twice</text>

              {/* Quorum Gate Node */}
              <rect x="644" y="114" width="166" height="90" rx="6" fill="#24212e" stroke="#171717" strokeWidth="1.5" />
              <text x="660" y="140" className="svg-node-kicker" fill="#dcd0ff">GATE</text>
              <text x="660" y="162" className="svg-node-title" fill="#fafafa">Quorum</text>
              <text x="660" y="182" className="svg-node-sub" fill="#dcd0ff">v1 pass · v2 block</text>

              {/* Source Nodes (visual plates synchronized with native keyboard buttons below) */}
              {[
                { id: "S1", x: 30, y: 48, w: 198, h: 52, title: "S1 · Trade Brief A", sub: "224 jobs/hr (secondary)", fill: "#fafafa", stroke: "#7350c2" },
                { id: "S2", x: 30, y: 144, w: 198, h: 52, title: "S2 · Industry Digest B", sub: "224 jobs/hr (secondary)", fill: "#fafafa", stroke: "#7350c2" },
                { id: "S3", x: 30, y: 236, w: 198, h: 52, title: "S3 · Lab R-09 (Primary)", sub: "Aster 178 · Bram 212", fill: "#e1f3e9", stroke: "#17634d" },
                { id: "S4", x: 422, y: 230, w: 200, h: 56, title: hasS4 ? "S4 · Primary Re-test" : "S4 · Added in v2", sub: "Bram 192 (< 200 floor)", fill: "#fce7e7", stroke: "#a22940" },
              ].map((n) => {
                const active = selectedId === n.id;
                return (
                  <g
                    key={n.id}
                    transform={`translate(${n.x}, ${n.y - (active ? 3 : 0)})`}
                    style={{ cursor: "pointer", transition: "transform 220ms cubic-bezier(.22,1,.36,1)" }}
                    onClick={() => setSelectedId(n.id)}
                  >
                    <rect
                      width={n.w}
                      height={n.h}
                      rx="6"
                      fill={n.fill}
                      stroke={active ? "#171717" : n.stroke}
                      strokeWidth={active ? 2.4 : 1.5}
                    />
                    <text x="12" y="22" className="svg-node-title" fill="#171717">{n.title}</text>
                    <text x="12" y="40" className="svg-node-sub" fill="#505056">{n.sub}</text>
                  </g>
                );
              })}
            </svg>

            {/* Accessible keyboard selector strip synced directly with SVG nodes */}
            <div className="eog-node-buttons" role="group" aria-label="Select evidence node">
              {["S1", "S2", "S3", "S4"].map((id) => {
                const active = selectedId === id;
                return (
                  <button
                    key={id}
                    type="button"
                    className={`eog-chip${active ? " is-active" : ""}`}
                    aria-pressed={active}
                    onClick={() => setSelectedId(id)}
                  >
                    <GitMerge size={13} aria-hidden="true" />
                    <span>{id} · {NODE_META[id].tag}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <aside className="origin-inspector" aria-live="polite">
            <span className="proof-label">{selectedId} · {NODE_META[selectedId].tag}</span>
            <h4 className="origin-inspector-title">
              {selectedSource ? selectedSource.title : `${selectedId} (introduced in revision v2)`}
            </h4>
            <p className="origin-inspector-val">{NODE_META[selectedId].value}</p>
            <p className="origin-inspector-role">{NODE_META[selectedId].role}</p>
            {selectedSource ? (
              <>
                <div className="origin-hash-row">
                  <code title={selectedSource.hash}>
                    SHA-256: {selectedSource.hash.slice(0, 12)}…{selectedSource.hash.slice(-6)}
                  </code>
                  <button
                    type="button"
                    className="copy-id-btn"
                    onClick={() => copyHash(selectedSource.hash)}
                    aria-label={`Copy SHA-256 for ${selectedSource.id}`}
                  >
                    {copiedHash ? <Check size={12} aria-hidden="true" /> : <Copy size={12} aria-hidden="true" />}
                    <span>{copiedHash ? "Copied" : "Copy"}</span>
                  </button>
                </div>
                <button type="button" className="btn btn-sm" onClick={() => onInspectSource(selectedSource.id)}>
                  Open recorded passages
                </button>
              </>
            ) : (
              <p className="mono-sm" style={{ margin: 0, color: "var(--mv-muted)" }}>
                Switch the replay below to Version 2 to inspect S4’s primary passages and exact hash.
              </p>
            )}
          </aside>
        </div>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <caption className="sr-only">Source origin deduplication table</caption>
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col">Class</th>
                <th scope="col">Origin Root</th>
                <th scope="col">Measured Value</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {["S1", "S2", "S3", "S4"].map((id) => (
                <tr key={id}>
                  <td style={{ fontWeight: 700 }}>{id}</td>
                  <td>{NODE_META[id].tag}</td>
                  <td>{id === "S1" || id === "S2" ? "OmniScale Bulletin Q3 (shared 1×)" : NODE_META[id].role}</td>
                  <td className="mono-sm">{NODE_META[id].value}</td>
                  <td>
                    {byId[id] ? (
                      <button type="button" className="source-chip" onClick={() => onInspectSource(id)}>
                        Inspect
                      </button>
                    ) : (
                      <span className="mono-sm">v2 only</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
