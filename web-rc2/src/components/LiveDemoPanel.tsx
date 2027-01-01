import { useState } from "react";
import { AlertTriangle, CheckCircle2, Play, Radio, ShieldAlert, XCircle } from "lucide-react";

interface LiveRouteResult {
  route_id: string;
  provider: string;
  requested_model: string;
  effective_model?: string;
  family: string;
  canonical_family?: string;
  role: string;
  pricing_tier: string;
  replaces?: string | null;
  status: "succeeded" | "failed" | "skipped";
  latency_ms?: number;
  usage?: { input_tokens: number | null; output_tokens: number | null };
  usage_status?: string;
  cost_credits?: string | null;
  provider_reported_usd?: string | null;
  schema_ok?: boolean;
  parsed?: Record<string, string | number | string[]>;
  error_code?: string;
  error_message?: string;
}

interface LiveDemoResponse {
  label: string;
  verified_approval: boolean;
  irys_custody: string;
  generated_at: string;
  scenario: { id: string; title: string; description: string };
  deterministic: { engine: string; verdict: string; selected?: string | null; note: string };
  council_summary: {
    attempted: number;
    succeeded: number;
    failed: number;
    independent_families: string[];
    independent_family_count: number;
    required_families: number;
    quorum_met: boolean;
    degraded_reason?: string | null;
  };
  routes: LiveRouteResult[];
  honest_notice: string;
}

const SCENARIO_OPTIONS = [
  { id: "procurement-usd-eur", label: "USD vs EUR currency conflict" },
  { id: "procurement-threshold-reopen", label: "Bram 212 vs 192 threshold reopen" },
  { id: "extraction-bram-212", label: "Cloudflare Gemma verbatim extraction" },
];

export function LiveDemoPanel() {
  const [scenario, setScenario] = useState(SCENARIO_OPTIONS[0].id);
  const [includeMetered, setIncludeMetered] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LiveDemoResponse | null>(null);

  const runLive = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/api/live-demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario, include_metered: includeMetered }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        setError(data?.error || `HTTP ${resp.status}`);
        setResult(null);
      } else {
        setResult(data as LiveDemoResponse);
      }
    } catch {
      setError("Live demo endpoint is unavailable in this offline replay build. Run locally with python -m modelverse or open the live Vercel deployment.");
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section
      id="live-demo"
      aria-labelledby="live-demo-heading"
      style={{
        borderTop: "1px solid var(--mv-line, #d4d2cc)",
        borderBottom: "1px solid var(--mv-line, #d4d2cc)",
        background: "#f8f7fb",
        padding: "clamp(28px, 4vw, 52px) clamp(14px, 4vw, 48px)",
        overflowX: "clip",
      }}
    >
      <div style={{ maxWidth: 1200, margin: "0 auto", display: "grid", gap: 20 }}>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-start", gap: 16 }}>
          <div>
            <div style={{ display: "inline-flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <Radio size={14} aria-hidden="true" color="#8c1d40" />
              <span
                className="proof-label"
                style={{
                  color: "#8c1d40",
                  background: "#f8e8ee",
                  padding: "3px 8px",
                  borderRadius: 999,
                  fontSize: "0.72rem",
                  letterSpacing: "0.06em",
                }}
              >
                LIVE ADVISORY · NO IRYS CUSTODY
              </span>
            </div>
            <h2
              id="live-demo-heading"
              className="section-title"
              style={{ fontSize: "clamp(1.55rem, 2.7vw, 2.2rem)", margin: 0 }}
            >
              Run curated live inference alongside the replay
            </h2>
            <p className="section-lead" style={{ marginTop: 8, maxWidth: 720 }}>
              Invokes the real Python <code>dissentra.quorum</code> + <code>dissentra.runtime_providers</code>{" "}
              engine over fixed non-confidential scenarios. Responses are labeled advisory only — never simulated approval or Irys custody.
            </p>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 10, maxWidth: "100%" }}>
            <label htmlFor="live-scenario-select" className="sr-only" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden" }}>
              Select curated scenario
            </label>
            <select
              id="live-scenario-select"
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
              style={{
                minHeight: 44,
                maxWidth: "100%",
                padding: "0 12px",
                borderRadius: 10,
                border: "1px solid #c9c4d6",
                background: "#fff",
                fontSize: "0.9rem",
              }}
            >
              {SCENARIO_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="btn btn-primary"
              onClick={runLive}
              disabled={loading}
              style={{ minHeight: 44 }}
            >
              <Play size={15} aria-hidden="true" />
              <span>{loading ? "Calling providers…" : "Run Live Demo"}</span>
            </button>
          </div>
        </div>

        <label style={{ display: "inline-flex", alignItems: "center", gap: 8, fontSize: "0.84rem", color: "#55555b", cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={includeMetered}
            onChange={(e) => setIncludeMetered(e.target.checked)}
          />
          Include authorized metered Adaption DeepSeek (capped via server-side runtime limit)
        </label>

        {error && (
          <div
            role="alert"
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "12px 14px",
              borderRadius: 12,
              border: "1px solid #e2b4bd",
              background: "#fff5f7",
              color: "#7a1c36",
              fontSize: "0.9rem",
            }}
          >
            <AlertTriangle size={16} aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {result && (
          <div style={{ display: "grid", gap: 16 }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
              <div style={{ background: "#fff", border: "1px solid #dcd6e8", borderRadius: 14, padding: 16 }}>
                <div className="proof-label" style={{ color: "var(--mv-deep-violet)", marginBottom: 6 }}>
                  Deterministic Hard-Constraint Engine
                </div>
                <div style={{ fontSize: "1.1rem", fontWeight: 700, textTransform: "uppercase" }}>
                  {result.deterministic.verdict}
                </div>
                <p style={{ margin: "6px 0 0", fontSize: "0.86rem", color: "#4a4a52" }}>
                  {result.deterministic.note}
                </p>
              </div>

              <div style={{ background: "#fff", border: "1px solid #dcd6e8", borderRadius: 14, padding: 16 }}>
                <div className="proof-label" style={{ color: result.council_summary.quorum_met ? "#176944" : "#8c1d40", marginBottom: 6 }}>
                  Independent Model Families ({result.council_summary.independent_family_count}/{result.council_summary.required_families})
                </div>
                <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                  {result.council_summary.independent_families.length
                    ? result.council_summary.independent_families.join(" · ")
                    : "None responded"}
                </div>
                <p style={{ margin: "6px 0 0", fontSize: "0.86rem", color: "#4a4a52" }}>
                  {result.council_summary.quorum_met
                    ? `${result.council_summary.succeeded}/${result.council_summary.attempted} routes succeeded · advisory only (no custody).`
                    : result.council_summary.degraded_reason}
                </p>
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 12 }}>
              {result.routes.map((r) => {
                const ok = r.status === "succeeded";
                const tokens =
                  r.usage && r.usage.input_tokens !== null && r.usage.output_tokens !== null
                    ? `${r.usage.input_tokens}/${r.usage.output_tokens} tok`
                    : "tokens: unknown";
                return (
                  <article
                    key={r.route_id}
                    style={{
                      background: "#fff",
                      border: `1px solid ${ok ? "#cfe3d9" : "#ead3d8"}`,
                      borderRadius: 14,
                      padding: 14,
                      display: "grid",
                      gap: 6,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                      <strong style={{ fontSize: "0.94rem" }}>{r.route_id}</strong>
                      <span
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: 4,
                          fontSize: "0.75rem",
                          fontWeight: 600,
                          color: ok ? "#176944" : "#8c1d40",
                        }}
                      >
                        {ok ? <CheckCircle2 size={13} aria-hidden="true" /> : <XCircle size={13} aria-hidden="true" />}
                        {r.status}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.78rem", color: "#55555b", wordBreak: "break-word" }}>
                      {r.effective_model || r.requested_model} · family: <code>{r.canonical_family || r.family}</code>
                      {r.replaces ? ` · replaces ${r.replaces}` : ""}
                    </div>
                    {ok && r.parsed ? (
                      <div style={{ fontSize: "0.84rem", background: "#f7f6fa", borderRadius: 8, padding: 8 }}>
                        <div>
                          <strong>{String(r.parsed.verdict ?? r.parsed.value ?? "")}</strong>
                          {r.parsed.cited_source_id
                            ? ` · cited: ${Array.isArray(r.parsed.cited_source_id) ? r.parsed.cited_source_id.join(", ") : r.parsed.cited_source_id}`
                            : ""}
                        </div>
                        <div style={{ color: "#4a4a52", marginTop: 4 }}>
                          {String(r.parsed.reason ?? r.parsed.quoted_excerpt ?? "")}
                        </div>
                      </div>
                    ) : (
                      <div style={{ fontSize: "0.82rem", color: "#8c1d40" }}>
                        {r.error_code}: {r.error_message || "unavailable"}
                      </div>
                    )}
                    <div style={{ fontSize: "0.75rem", color: "#66666f" }}>
                      {r.latency_ms ? `${Math.round(r.latency_ms)} ms` : "no latency"} · {tokens} · cost: {r.cost_credits ?? "unknown"}
                    </div>
                  </article>
                );
              })}
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.8rem", color: "#55555b" }}>
              <ShieldAlert size={14} aria-hidden="true" />
              <span>{result.honest_notice}</span>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
