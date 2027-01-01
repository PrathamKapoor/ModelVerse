import { ArrowRight } from "lucide-react";

interface ProofBridgeProps {
  activeVersion: 1 | 2;
  onJumpFactory: () => void;
}

export function ProofBridge({ activeVersion, onJumpFactory }: ProofBridgeProps) {
  const stations = [
    { idx: "01", label: "Sources → roots", value: activeVersion === 2 ? "4 sources · 3 roots" : "3 sources · 2 roots" },
    { idx: "02", label: "Council seats", value: "3 recorded (2 families) · 6 cfg" },
    { idx: "03", label: "Decision state", value: activeVersion === 2 ? "v2 Blocked · HTTP 409 stale" : "v1 Approved (rev 67)" },
    { idx: "04", label: "Verification", value: "Quorum 23/23 · 96/96 matrix" },
  ];

  return (
    <section className="proof-bridge" aria-label="Decision conveyor summary">
      <div className="proof-bridge-rail" aria-hidden="true">
        <span className="bridge-roller" />
        <span className="bridge-track" />
        <span className={`bridge-token${activeVersion === 2 ? " is-v2" : ""}`} />
        <span className="bridge-roller" />
      </div>
      <div className="proof-bridge-grid">
        {stations.map((s) => (
          <div key={s.idx} className="bridge-station">
            <span className="bridge-idx">{s.idx}</span>
            <span className="bridge-label">{s.label}</span>
            <strong className="bridge-val">{s.value}</strong>
          </div>
        ))}
        <button type="button" className="bridge-cta" onClick={onJumpFactory}>
          <span>Enter factory</span>
          <ArrowRight size={15} aria-hidden="true" />
        </button>
      </div>
    </section>
  );
}
