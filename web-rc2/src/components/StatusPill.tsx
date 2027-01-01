import { CheckCircle2, AlertTriangle, XCircle, HelpCircle } from "lucide-react";

const GOOD = new Set([
  "supported",
  "pass",
  "passed",
  "approve",
  "approved",
  "synced",
  "known",
  "selected",
  "completed",
]);
const WARN = new Set([
  "qualified",
  "insufficient",
  "unverified",
  "hypothesis",
  "scope_unresolved",
  "awaiting_review",
  "partial",
]);
const BAD = new Set(["blocked", "fail", "failed", "disputed", "contradicted", "excluded", "rejected"]);

function labelFor(value: string): string {
  return value
    .replaceAll("_", " ")
    .replaceAll("-", " ")
    .replace(/\b\w/g, (m) => m.toUpperCase());
}

export function StatusPill({ status, label }: { status: string; label?: string }) {
  const norm = status.toLowerCase();
  const tone = GOOD.has(norm) ? "good" : BAD.has(norm) ? "bad" : WARN.has(norm) ? "warn" : "unknown";
  const Icon =
    tone === "good" ? CheckCircle2 : tone === "bad" ? XCircle : tone === "warn" ? AlertTriangle : HelpCircle;
  return (
    <span className="status-pill" data-tone={tone}>
      <Icon size={13} strokeWidth={2.2} aria-hidden="true" />
      <span>{label ?? labelFor(status)}</span>
    </span>
  );
}
