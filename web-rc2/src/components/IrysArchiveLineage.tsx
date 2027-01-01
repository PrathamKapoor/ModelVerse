import { useState } from "react";
import { Archive, Check, Copy, Lock } from "lucide-react";
import type { ReplayDataset } from "../types/modelverse";

function ShortHash({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard?.writeText(value).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }).catch(() => {});
  };
  return (
    <div className="archive-hash">
      <span className="archive-hash-label">{label}</span>
      <code title={value}>{value.slice(0, 12)}…{value.slice(-6)}</code>
      <button type="button" className="archive-copy-btn" onClick={copy} aria-label={`Copy ${label} ${value}`}>
        {copied ? <Check size={12} aria-hidden="true" /> : <Copy size={12} aria-hidden="true" />}
        <span>{copied ? "Copied" : "Copy"}</span>
      </button>
    </div>
  );
}

export function IrysArchiveLineage({ data }: { data: ReplayDataset }) {
  const v1 = data.versions[0];
  const v2 = data.versions[1];
  return (
    <section className="archive-dark-band" id="archive" aria-labelledby="archive-heading">
      <div className="archive-dark-inner">
        <div className="archive-dark-head">
          <div>
            <span className="archive-kicker">
              <Archive size={13} aria-hidden="true" />
              <span>Durable decision archive · Local Irys Blackboard 1.1.0 MCP</span>
            </span>
            <h2 id="archive-heading" className="archive-dark-title">
              History is linked, never overwritten.
            </h2>
            <p className="archive-dark-lead">
              Every accepted review and reopening commits a distinct immutable packet. Stale approval
              attempts against the superseded version failed closed with HTTP {data.proof.rejectedApprovals[0]}.
            </p>
          </div>
          <div className="archive-http-plate">
            <Lock size={15} aria-hidden="true" />
            <span>Stale approval → HTTP {data.proof.rejectedApprovals[0]}</span>
          </div>
        </div>

        {/* Original parent -> child SVG lineage chain */}
        <svg
          viewBox="0 0 920 156"
          className="archive-lineage-svg"
          role="img"
          aria-labelledby="lineage-svg-title lineage-svg-desc"
          focusable="false"
        >
          <title id="lineage-svg-title">Parent to child Irys Blackboard revision lineage</title>
          <desc id="lineage-svg-desc">
            Version 1 approved at revision 67, challenged at revision 68 when S4 contradicted throughput, spawning linked child board Version 2 in blocked state while preserving Version 1 intact.
          </desc>
          <line x1="210" y1="78" x2="292" y2="78" stroke="#dcd0ff" strokeWidth="2" />
          <polygon points="292,73 302,78 292,83" fill="#dcd0ff" />
          <line x1="510" y1="78" x2="592" y2="78" stroke="#f09ca9" strokeWidth="2" strokeDasharray="6 4" />
          <polygon points="592,73 602,78 592,83" fill="#f09ca9" />

          <rect x="20" y="34" width="190" height="88" rx="6" fill="#322e42" stroke="#b8a2f0" strokeWidth="1.5" />
          <text x="36" y="60" className="svg-dark-kicker">REV 67 · PRESERVED</text>
          <text x="36" y="84" className="svg-dark-title">v1 Approved</text>
          <text x="36" y="106" className="svg-dark-sub">Bram · 212 jobs/hr</text>

          <rect x="304" y="34" width="206" height="88" rx="6" fill="#3d2834" stroke="#f09ca9" strokeWidth="1.5" />
          <text x="320" y="60" className="svg-dark-kicker" fill="#ffd2d9">REV 68 · CHALLENGE</text>
          <text x="320" y="84" className="svg-dark-title">v1 Reopened</text>
          <text x="320" y="106" className="svg-dark-sub">S4 conflict · HTTP 409</text>

          <rect x="604" y="34" width="296" height="88" rx="6" fill="#1e2420" stroke="#78c49e" strokeWidth="1.5" />
          <text x="620" y="60" className="svg-dark-kicker" fill="#b7ebd0">CHILD BOARD · CURRENT</text>
          <text x="620" y="84" className="svg-dark-title">v2 Blocked (Awaiting Proof)</text>
          <text x="620" y="106" className="svg-dark-sub">Parent linked · 0 fabricated claims</text>
        </svg>

        <div className="archive-cards-row">
          <div className="archive-card">
            <span className="archive-kicker">Parent · v1 Historic</span>
            <ShortHash label="Board" value={v1.irys.boardId} />
            <ShortHash label="Packet" value={v1.irys.packetId} />
            <ShortHash label="Digest" value={v1.digest} />
          </div>
          {v2 && (
            <div className="archive-card">
              <span className="archive-kicker">Child · v2 Current</span>
              <ShortHash label="Board" value={v2.irys.boardId} />
              <ShortHash label="Packet" value={v2.irys.packetId} />
              <ShortHash label="Digest" value={v2.digest} />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
