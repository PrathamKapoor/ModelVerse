import { useRef, useState } from "react";
import { ArrowRight, ExternalLink, Layers, ShieldCheck } from "lucide-react";
import rawReplay from "./data/replayData.json";
import { SCENE_MANIFEST } from "./data/scenes";
import type { ReplayDataset, SourceRecord } from "./types/modelverse";
import { SiteNav } from "./components/SiteNav";
import { ScenePlayer } from "./components/ScenePlayer";
import { EvidenceOriginGraph } from "./components/EvidenceOriginGraph";
import { ThresholdRuler } from "./components/ThresholdRuler";
import { RecordedReplay } from "./components/RecordedReplay";
import { IrysArchiveLineage } from "./components/IrysArchiveLineage";
import { SourceDrawer } from "./components/SourceDrawer";

const replayData = rawReplay as unknown as ReplayDataset;
// Stage A stays exclusively in the Hero. Below-fold Decision Factory unfolds B -> C -> D -> E cleanly.
const STORY_SCENES = SCENE_MANIFEST.filter((s) => s.id !== "intake");

export function App() {
  const [selectedSceneId, setSelectedSceneId] = useState(STORY_SCENES[0].id);
  const [graphSource, setGraphSource] = useState<SourceRecord | null>(null);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const heroScene = SCENE_MANIFEST[0];
  const activeScene = STORY_SCENES.find((s) => s.id === selectedSceneId) ?? STORY_SCENES[0];
  const activeIdx = STORY_SCENES.findIndex((s) => s.id === activeScene.id);

  // Merge v1 + v2 sources so EvidenceOriginGraph inspector can open S1..S4 directly
  const allSources = [
    ...replayData.versions[0].sources,
    ...(replayData.versions[1]?.sources.filter(
      (s2) => !replayData.versions[0].sources.some((s1) => s1.id === s2.id)
    ) ?? []),
  ];

  // WAI-ARIA automatic-activation tablist keyboard handler (roving tabIndex + arrows + Home/End)
  const onStoryKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    let next = -1;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") {
      next = (activeIdx + 1) % STORY_SCENES.length;
    } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
      next = (activeIdx - 1 + STORY_SCENES.length) % STORY_SCENES.length;
    } else if (e.key === "Home") {
      next = 0;
    } else if (e.key === "End") {
      next = STORY_SCENES.length - 1;
    }
    if (next >= 0) {
      e.preventDefault();
      setSelectedSceneId(STORY_SCENES[next].id);
      tabRefs.current[next]?.focus();
    }
  };

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>

      <SiteNav />

      <main id="main" tabIndex={-1} className="arch-frame">
        {/* PRESERVED RC3/RC4 HERO & FRAMELESS BLENDER STAGE */}
        <section className="hero-grid" aria-labelledby="hero-title">
          <div className="hero-copy-cell">
            <div>
              <p className="proof-label" style={{ margin: "0 0 12px", color: "var(--mv-deep-violet)" }}>
                Recorded synthetic case · THINK TOGETHER
              </p>
              <h1 className="hero-headline" id="hero-title" style={{ fontSize: "clamp(2.55rem, 4.9vw, 4.35rem)" }}>
                Why did this approval reopen?
              </h1>
              <p className="hero-value">
                Bram passed at <strong>212 jobs/hr</strong> (200 min) — then a second lab measured <strong>192</strong>.
              </p>
            </div>

            <div className="hero-actions">
              <a className="btn btn-primary" href="#replay-constraints">
                <span>Compare the measurements</span>
                <ArrowRight size={16} aria-hidden="true" />
              </a>
              <a className="btn-link" href="#setup">
                Local setup
              </a>
            </div>
          </div>

          <div className="hero-stage-cell">
            <ScenePlayer scene={heroScene} priority />
          </div>
        </section>

        {/* A. Architectural 4-Cell Proof Rail */}
        <section className="proof-strip" aria-label="Recorded investigation metadata">
          <div className="proof-cell proof-span-4">
            <span className="proof-label">01 · Model diversity</span>
            <span className="proof-val">6 configured seats · 3 recorded (2 families)</span>
          </div>
          <div className="proof-cell proof-span-3">
            <span className="proof-label">02 · Living decision</span>
            <span className="proof-val">v1 Approved → v2 Blocked (HTTP 409)</span>
          </div>
          <div className="proof-cell proof-span-3">
            <span className="proof-label">03 · Verification suites</span>
            <span className="proof-val">
              Quorum {replayData.quorumSuite.passed}/{replayData.quorumSuite.total} · 96/96 numeric matrix
            </span>
          </div>
          <div className="proof-cell proof-span-2">
            <span className="proof-label">04 · Public mode</span>
            <span className="proof-val">Read-only · No key</span>
          </div>
        </section>

        {/* B. Persistent Decision Factory Narrative (Single controlled chapter state, WAI-ARIA roving tabIndex) */}
        <section className="story-band" id="factory" aria-labelledby="factory-heading">
          <div className="story-intro-cell">
            <div className="story-intro-left">
              <span className="proof-label" style={{ color: "var(--mv-deep-violet)" }}>
                A decision is not a one-time answer
              </span>
              <h2 className="section-title" id="factory-heading" style={{ marginTop: 6 }}>
                How a decision gets assembled
              </h2>
              <p className="section-lead">
                Stage A sits at intake above. Step down the rail to inspect isolated council openings,
                origin deduplication, hard-constraint fit, and immutable reopening on Irys Blackboard.
              </p>
            </div>
            <div className="story-intro-right">
              <span className="proof-label" style={{ color: "#362f4b" }}>Core promise</span>
              <p style={{ margin: "6px 0 0", fontWeight: 600, fontSize: "0.98rem", color: "var(--mv-ink)" }}>
                Decisions that stay accountable when evidence changes. Agreement alone never overrides primary proof.
              </p>
            </div>
          </div>

          <div
            className="story-rails-cell"
            role="tablist"
            aria-orientation="vertical"
            aria-label="Decision Factory chapters"
            onKeyDown={onStoryKeyDown}
          >
            {STORY_SCENES.map((scene, idx) => {
              const selected = scene.id === activeScene.id;
              return (
                <button
                  key={scene.id}
                  ref={(el) => { tabRefs.current[idx] = el; }}
                  id={`story-tab-${scene.id}`}
                  type="button"
                  role="tab"
                  className="story-step-btn"
                  aria-selected={selected}
                  aria-controls={`story-panel-${scene.id}`}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => setSelectedSceneId(scene.id)}
                >
                  <span className="step-code">{scene.code}</span>
                  <span>
                    <span className="step-title">{scene.title}</span>
                    <span className="step-meaning">{scene.meaning}</span>
                  </span>
                </button>
              );
            })}
          </div>

          <div
            className="story-stage-cell"
            role="tabpanel"
            id={`story-panel-${activeScene.id}`}
            aria-labelledby={`story-tab-${activeScene.id}`}
          >
            <ScenePlayer scene={activeScene} className="story-stage" />
            <div className="story-action-bar">
              <p>
                <strong>Stage {activeScene.code}:</strong> {activeScene.meaning}
              </p>
              <a className="btn btn-sm" href={activeScene.evidenceHref}>
                {activeScene.evidenceLabel}
              </a>
            </div>
          </div>
        </section>

        {/* C. Evidence Origin Graph — Signature Editable SVG Artwork */}
        <section className="evidence-lab-band" id="evidence" aria-labelledby="evidence-heading">
          <div className="evidence-lab-intro">
            <span className="proof-label" style={{ color: "var(--mv-deep-violet)" }}>
              Provenance &amp; Independence
            </span>
            <h2 className="section-title" id="evidence-heading" style={{ fontSize: "clamp(1.7rem, 2.9vw, 2.45rem)", marginTop: 6 }}>
              Four sources. Three independent roots.
            </h2>
            <p className="section-lead">
              Two secondary trade briefs both echoed OmniScale Bulletin Q3. Quorum collapses shared roots
              before comparing against independent lab testing—then surfaces S4’s contradiction explicitly.
            </p>
          </div>
          <EvidenceOriginGraph
            sources={allSources}
            onInspectSource={(sid) => {
              const found = allSources.find((s) => s.id === sid);
              if (found) setGraphSource(found);
            }}
          />
        </section>

        {/* D. Signature Moment Below Hero — Calibrated Threshold Ruler (212 -> 192 vs 200 floor) */}
        <ThresholdRuler />

        {/* E. Precision Interactive Read-Only Replay Workbench */}
        <RecordedReplay data={replayData} />

        {/* F. Dark Contrast Durable Archive & SVG Parent -> Child Lineage */}
        <IrysArchiveLineage data={replayData} />

        {/* G. Verification, Honest Limits & Local Setup */}
        <section className="verify-band" id="setup" aria-labelledby="setup-heading">
          <div className="verify-left">
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <ShieldCheck size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
              <span className="proof-label" style={{ color: "var(--mv-ink)" }}>Qualification &amp; honest limits</span>
            </div>
            <h2 className="section-title" id="setup-heading" style={{ fontSize: "clamp(1.6rem, 2.6vw, 2.25rem)" }}>
              Read-only publicly. Full council locally.
            </h2>
            <p className="section-lead">
              Public multi-user live inference remains disabled (G7 HOLD). This public site is a static recorded
              replay with zero keys. Local FastAPI enforces the RC5.1 unified Decision Contract across verified,
              deep, and adaptive routes, server-derived pdfplumber tables, exact Decimal comparability, and
              atomic SQLite outbox + Blackboard 1.1.0 MCP custody.
            </p>
          </div>

          <div className="verify-right">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Layers size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
              <h3 style={{ margin: 0, fontFamily: "var(--mv-font-display)", fontSize: "1.15rem" }}>
                Run the local loopback workspace (RC5.1)
              </h3>
            </div>
            <pre className="code-block">
{`git clone https://github.com/PrathamKapoor/ModelVerse.git
cd ModelVerse
git checkout modelverse-rc5.1
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.lock.txt -r requirements-docs.txt
.\\.venv\\Scripts\\python.exe scripts\\install_blackboard.py
.\\.venv\\Scripts\\python.exe -m modelverse   # http://127.0.0.1:8765`}
            </pre>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
              <a
                className="btn btn-sm btn-primary"
                href="https://github.com/PrathamKapoor/ModelVerse"
                target="_blank"
                rel="noreferrer"
              >
                <span>Open GitHub repository</span>
                <ExternalLink size={13} aria-hidden="true" />
              </a>
              <a className="btn btn-sm" href="#replay">
                Inspect recorded decision
              </a>
            </div>
          </div>
        </section>

        <footer className="site-footer">
          <div className="footer-row">
            <span>ModelVerse 1.0 RC5.1 · Decisions that stay accountable when evidence changes · Recorded synthetic replay</span>
            <a href="#top">Back to top</a>
          </div>
        </footer>
      </main>

      <SourceDrawer
        source={graphSource}
        targetLocator={null}
        onClose={() => setGraphSource(null)}
      />
    </>
  );
}

export default App;
