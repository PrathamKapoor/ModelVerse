import { useState } from "react";
import { ArrowRight, ExternalLink, Layers, ShieldCheck } from "lucide-react";
import rawReplay from "./data/replayData.json";
import { SCENE_MANIFEST } from "./data/scenes";
import type { ReplayDataset, SourceRecord } from "./types/modelverse";
import { SiteNav } from "./components/SiteNav";
import { ScenePlayer } from "./components/ScenePlayer";
import { ProofBridge } from "./components/ProofBridge";
import { DecisionFactoryStage } from "./components/DecisionFactoryStage";
import { EvidenceOriginGraph } from "./components/EvidenceOriginGraph";
import { ThresholdRuler } from "./components/ThresholdRuler";
import { RecordedReplay } from "./components/RecordedReplay";
import { LiveDemoPanel } from "./components/LiveDemoPanel";
import { IrysArchiveLineage } from "./components/IrysArchiveLineage";
import { SourceDrawer } from "./components/SourceDrawer";

const replayData = rawReplay as unknown as ReplayDataset;

export function App() {
  // Single shared RC5.2 state connecting Factory <-> ThresholdRuler <-> Replay <-> ProofBridge
  const [activeChapter, setActiveChapter] = useState(0);
  const [activeVersion, setActiveVersion] = useState<1 | 2>(1);
  const [graphSource, setGraphSource] = useState<SourceRecord | null>(null);
  const heroScene = SCENE_MANIFEST[0];

  // Merge v1 + v2 sources so EvidenceOriginGraph inspector can open S1..S4 directly
  const allSources = [
    ...replayData.versions[0].sources,
    ...(replayData.versions[1]?.sources.filter(
      (s2) => !replayData.versions[0].sources.some((s1) => s1.id === s2.id)
    ) ?? []),
  ];

  const handleSelectChapter = (idx: number) => {
    setActiveChapter(idx);
    if (idx === 5) setActiveVersion(2);
    else if (idx === 4) setActiveVersion(1);
  };

  const handleToggleVersion = (ver: 1 | 2) => {
    setActiveVersion(ver);
    if (ver === 2 && activeChapter === 4) setActiveChapter(5);
    else if (ver === 1 && activeChapter === 5) setActiveChapter(4);
  };

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>

      <SiteNav />

      <main id="main" tabIndex={-1} className="arch-frame">
        {/* FROZEN RC5.1 HERO & FRAMELESS BLENDER CLIP A STAGE */}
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

        {/* A. Bridge: Conveyor of Proof */}
        <ProofBridge
          activeVersion={activeVersion}
          onJumpFactory={() => {
            document.getElementById("factory")?.scrollIntoView({ behavior: "smooth" });
          }}
        />

        {/* B. Sculptural 6-Chapter Interactive Decision Factory (replaces old 4-card + giant video band!) */}
        <DecisionFactoryStage
          activeChapter={activeChapter}
          activeVersion={activeVersion}
          onSelectChapter={handleSelectChapter}
          onToggleVersion={handleToggleVersion}
          scenes={SCENE_MANIFEST}
        />

        {/* C. Evidence Origin Graph — Asymmetric Editorial Spread */}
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

        {/* D. Killer Moment — Calibrated Threshold Ruler synced to shared v1/v2 state */}
        <ThresholdRuler
          activeVersion={activeVersion}
          onToggleVersion={handleToggleVersion}
        />

        {/* E. Precision Interactive Read-Only Replay Workbench synced to shared v1/v2 state */}
        <RecordedReplay
          data={replayData}
          activeVersion={activeVersion}
          onToggleVersion={handleToggleVersion}
        />

        {/* E2. RC5.3 Curated Live Advisory Demo (no custody / separate from recorded replay) */}
        <LiveDemoPanel />

        {/* F. Dark Contrast Durable Archive & SVG Parent -> Child Lineage */}
        <IrysArchiveLineage data={replayData} />

        {/* G. Product Loop, Honest Limits & Local Setup */}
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
              Public multi-user live inference remains disabled (G7 HOLD). This public site at{" "}
              <strong>modelverse.prathkap.in</strong> is a static recorded replay with zero keys. Local FastAPI
              enforces the locked RC5.1 Decision Contract across verified, deep, and adaptive routes, server-derived{" "}
              <code>pdfplumber</code> tables, exact Decimal comparability, and atomic SQLite outbox + Blackboard 1.1.0 MCP custody.
            </p>
          </div>

          <div className="verify-right">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Layers size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
              <h3 style={{ margin: 0, fontFamily: "var(--mv-font-display)", fontSize: "1.15rem" }}>
                Run the local loopback workspace (RC5.2)
              </h3>
            </div>
            <pre className="code-block">
{`git clone https://github.com/PrathamKapoor/ModelVerse.git
cd ModelVerse
git checkout modelverse-rc5.2
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.lock.txt -r requirements-docs.txt
.\\.venv\\Scripts\\python.exe scripts\\install_blackboard.py
.\\.venv\\Scripts\\python.exe -m modelverse   # http://127.0.0.1:8765`}
            </pre>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
              <a
                className="btn btn-sm btn-primary"
                href="https://github.com/PrathamKapoor/ModelVerse/tree/modelverse-rc5.2"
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
            <span>ModelVerse 1.0 RC5.2 · modelverse.prathkap.in · Decisions that stay accountable when evidence changes</span>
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
