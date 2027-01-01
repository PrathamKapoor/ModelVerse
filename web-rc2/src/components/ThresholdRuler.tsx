import { useState } from "react";
import { AlertTriangle, CheckCircle2, RotateCcw } from "lucide-react";

const MIN_VAL = 160;
const MAX_VAL = 240;
const THRESHOLD = 200;
const V1_VAL = 212;
const V2_VAL = 192;

function toX(value: number): number {
  const clamped = Math.max(MIN_VAL, Math.min(MAX_VAL, value));
  return 60 + ((clamped - MIN_VAL) / (MAX_VAL - MIN_VAL)) * 700;
}

interface ThresholdRulerProps {
  activeVersion?: 1 | 2;
  onToggleVersion?: (ver: 1 | 2) => void;
}

export function ThresholdRuler({ activeVersion, onToggleVersion }: ThresholdRulerProps = {}) {
  const [localPhase, setLocalPhase] = useState<"v1" | "v2">("v2");
  const phase: "v1" | "v2" = activeVersion ? (activeVersion === 1 ? "v1" : "v2") : localPhase;
  const setPhase = (next: "v1" | "v2") => {
    setLocalPhase(next);
    onToggleVersion?.(next === "v1" ? 1 : 2);
  };
  const currentVal = phase === "v1" ? V1_VAL : V2_VAL;
  const xFloor = toX(THRESHOLD);
  const xV1 = toX(V1_VAL);
  const xV2 = toX(V2_VAL);
  const xActive = phase === "v1" ? xV1 : xV2;
  const ticks = [160, 170, 180, 190, 200, 210, 220, 230, 240];

  return (
    <section className="ruler-band" id="threshold-moment" aria-labelledby="ruler-heading">
      <div className="ruler-head">
        <div>
          <span className="proof-label" style={{ color: phase === "v2" ? "#a22940" : "#17634d" }}>
            {phase === "v2" ? "Evidence change · Unresolved / approval blocked" : "Version 1 snapshot · Historic approval intact"}
          </span>
          <h2 id="ruler-heading" className="section-title" style={{ fontSize: "clamp(1.65rem, 2.9vw, 2.45rem)", marginTop: 6 }}>
            {phase === "v2" ? "Bram: 212 → 192 jobs/hr against a 200 floor." : "Bram passed at 212 jobs/hr (+12 above floor)."}
          </h2>
          <p className="section-lead" style={{ marginTop: 8 }}>
            {phase === "v2"
              ? "When primary replication S4 conflicted with S3, Quorum marked the decision unresolved and blocked approval. Version 1 approval stays preserved as history—it is never silently overwritten."
              : "At revision 67, Lab R-09 measured Bram at 212 jobs/hr with zero conflicting primary readings, permitting human approval."}
          </p>
        </div>

        <div className="ruler-controls" role="group" aria-label="Compare Bram throughput revision">
          <button
            type="button"
            className={`btn btn-sm${phase === "v1" ? " btn-primary" : ""}`}
            aria-pressed={phase === "v1"}
            onClick={() => setPhase("v1")}
          >
            <CheckCircle2 size={14} aria-hidden="true" />
            <span>v1 · 212 jobs/hr</span>
          </button>
          <button
            type="button"
            className={`btn btn-sm${phase === "v2" ? " btn-primary" : ""}`}
            aria-pressed={phase === "v2"}
            onClick={() => setPhase("v2")}
          >
            <AlertTriangle size={14} aria-hidden="true" />
            <span>Add S4 · 192 jobs/hr</span>
          </button>
        </div>
      </div>

      <div className="ruler-stage">
        <div className="ruler-readout" aria-live="polite">
          <div className="ruler-odometer">
            <span className="ruler-num">{currentVal}</span>
            <span className="ruler-unit">jobs/hr</span>
          </div>
          <div className="ruler-status-block">
            {phase === "v2" ? (
              <>
                <span className="status-pill" data-tone="bad">
                  <AlertTriangle size={13} aria-hidden="true" />
                  <span>Unresolved · Approval blocked (−20 vs v1)</span>
                </span>
                <span className="mono-sm">Below 200 minimum by 8 · v1 approval preserved as history</span>
              </>
            ) : (
              <>
                <span className="status-pill" data-tone="good">
                  <CheckCircle2 size={13} aria-hidden="true" />
                  <span>Pass · +12 above 200 floor</span>
                </span>
                <span className="mono-sm">Historic human approval at Irys revision 67</span>
              </>
            )}
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setPhase(phase === "v2" ? "v1" : "v2")}
            aria-label="Replay threshold comparison"
          >
            <RotateCcw size={13} aria-hidden="true" />
            <span>{phase === "v2" ? "Show v1" : "Trigger S4"}</span>
          </button>
        </div>

        <svg
          viewBox="0 0 820 144"
          className="ruler-svg"
          role="img"
          aria-labelledby="ruler-svg-title ruler-svg-desc"
          focusable="false"
        >
          <title id="ruler-svg-title">Calibrated throughput constraint ruler</title>
          <desc id="ruler-svg-desc">
            Horizontal scale from 160 to 240 jobs per hour with a hard minimum threshold at 200. Version 1 measured 212 (pass). New source S4 measured 192 (8 below minimum, delta minus 20, unresolved approval blocked).
          </desc>
          {/* Shaded fail/pass bands */}
          <rect x="60" y="54" width={xFloor - 60} height="16" fill="#fce7e7" />
          <rect x={xFloor} y="54" width={760 - xFloor} height="16" fill="#e1f3e9" />
          <line x1="60" y1="62" x2="760" y2="62" stroke="#171717" strokeWidth="1.5" />

          {/* Calibrated ticks */}
          {ticks.map((t) => {
            const x = toX(t);
            const major = t % 20 === 0;
            return (
              <g key={t}>
                <line x1={x} y1={major ? 46 : 54} x2={x} y2={major ? 78 : 70} stroke="#171717" strokeWidth={major ? 1.5 : 1} />
                <text x={x} y="96" textAnchor="middle" className="svg-ruler-tick">{t}</text>
              </g>
            );
          })}

          {/* Hard minimum threshold line (breaks cleanly around '200' label) */}
          <line x1={xFloor} y1="26" x2={xFloor} y2="80" stroke="#171717" strokeWidth="2.2" strokeDasharray="4 3" />
          <line x1={xFloor} y1="104" x2={xFloor} y2="116" stroke="#171717" strokeWidth="2.2" strokeDasharray="4 3" />
          <rect x={xFloor - 58} y="2" width="116" height="22" rx="4" fill="#171717" />
          <text x={xFloor} y="17" textAnchor="middle" className="svg-ruler-cap">MIN 200 floor</text>

          {/* Delta arrow from v1 -> v2 */}
          {phase === "v2" && (
            <g>
              <line x1={xV1} y1="44" x2={xV2 + 8} y2="44" stroke="#a22940" strokeWidth="2" />
              <polygon points={`${xV2 + 8},39 ${xV2},44 ${xV2 + 8},49`} fill="#a22940" />
              <text x={xV1 - 24} y="38" textAnchor="middle" className="svg-ruler-delta">−20</text>
            </g>
          )}

          {/* Historic v1 marker */}
          <circle cx={xV1} cy="62" r="7" fill={phase === "v1" ? "#17634d" : "#fafafa"} stroke="#17634d" strokeWidth="2.2" />
          <text x={xV1} y="122" textAnchor="middle" className="svg-ruler-label" fill="#17634d">v1: 212</text>

          {/* Active animated marker */}
          <circle
            cx={xActive}
            cy="62"
            r="11"
            fill="none"
            stroke={phase === "v2" ? "#a22940" : "#17634d"}
            strokeWidth="2"
            style={{ transition: "cx 360ms cubic-bezier(.22,1,.36,1)" }}
          />
          {phase === "v2" && (
            <>
              <circle cx={xV2} cy="62" r="7" fill="#a22940" stroke="#171717" strokeWidth="1.5" />
              <text x={xV2} y="122" textAnchor="middle" className="svg-ruler-label" fill="#a22940">S4: 192</text>
            </>
          )}
        </svg>
      </div>
    </section>
  );
}
