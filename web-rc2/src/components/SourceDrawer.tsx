import { useEffect, useRef } from "react";
import { X } from "lucide-react";
import type { SourceRecord } from "../types/modelverse";

interface SourceDrawerProps {
  source: SourceRecord | null;
  targetLocator: string | null;
  onClose: () => void;
}

export function SourceDrawer({ source, targetLocator, onClose }: SourceDrawerProps) {
  const closeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!source) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [source, onClose]);

  if (!source) return null;

  return (
    <div
      className="drawer-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="source-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="drawer-panel">
        <div className="drawer-head">
          <div>
            <p className="mono-sm" style={{ margin: 0 }}>
              {source.id} · {source.kind} · {source.access}
            </p>
            <h3 id="source-drawer-title" style={{ margin: "4px 0 0", fontFamily: "var(--mv-font-display)" }}>
              {source.title}
            </h3>
          </div>
          <button
            ref={closeRef}
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label="Close source drawer"
          >
            <X size={15} aria-hidden="true" />
            <span>Close</span>
          </button>
        </div>

        <dl style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "6px 14px", margin: 0, fontSize: "0.86rem" }}>
          <dt style={{ fontWeight: 600, color: "var(--mv-muted)" }}>Origin</dt>
          <dd style={{ margin: 0 }}>{source.origin}</dd>
          {source.originBasis && (
            <>
              <dt style={{ fontWeight: 600, color: "var(--mv-muted)" }}>Basis</dt>
              <dd style={{ margin: 0 }}>{source.originBasis}</dd>
            </>
          )}
          <dt style={{ fontWeight: 600, color: "var(--mv-muted)" }}>SHA-256</dt>
          <dd className="mono-sm" style={{ margin: 0 }}>
            {source.hash}
          </dd>
        </dl>

        <div>
          <h4 style={{ margin: "4px 0 8px", fontSize: "0.9rem" }}>Recorded passages</h4>
          {source.passages.map((p) => (
            <div
              key={p.locator}
              className={`passage-item${targetLocator === p.locator ? " is-target" : ""}`}
            >
              <span className="mono-sm" style={{ fontWeight: 700, marginRight: 8 }}>
                {p.locator}
              </span>
              <span>{p.excerpt}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
