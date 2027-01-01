import { useEffect, useRef } from "react";
import { X } from "lucide-react";
import type { SourceRecord } from "../types/modelverse";

interface SourceDrawerProps {
  source: SourceRecord | null;
  targetLocator: string | null;
  onClose: () => void;
}

/**
 * F14: Native modal <dialog> so Tab / Shift+Tab stay trapped inside the drawer,
 * Escape closes cleanly, and focus automatically restores to the triggering element.
 */
export function SourceDrawer({ source, targetLocator, onClose }: SourceDrawerProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const openerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (source) {
      if (!dialog.open) {
        openerRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [source]);

  const handleClose = () => {
    const opener = openerRef.current;
    openerRef.current = null;
    onClose();
    if (opener && opener.isConnected) {
      window.setTimeout(() => opener.focus(), 0);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDialogElement>) => {
    if (e.key !== "Tab" || !dialogRef.current) return;
    const focusables = Array.from(
      dialogRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      )
    );
    if (focusables.length === 0) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="drawer-dialog"
      aria-labelledby="source-drawer-title"
      onKeyDown={handleKeyDown}
      onCancel={(e) => {
        e.preventDefault();
        handleClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) handleClose();
      }}
    >
      {source && (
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
              type="button"
              className="btn btn-sm"
              onClick={handleClose}
              aria-label="Close source drawer"
              autoFocus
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
      )}
    </dialog>
  );
}
