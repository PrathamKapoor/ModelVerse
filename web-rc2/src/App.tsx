import { useState } from "react";
import { ArrowRight, ExternalLink, Layers, ShieldCheck } from "lucide-react";
import rawReplay from "./data/replayData.json";
import { SCENE_MANIFEST } from "./data/scenes";
import type { ReplayDataset } from "./types/modelverse";
import { SiteNav } from "./components/SiteNav";
import { ScenePlayer } from "./components/ScenePlayer";
import { RecordedReplay } from "./components/RecordedReplay";

const replayData = rawReplay as unknown as ReplayDataset;

export function App() {
  const [selectedSceneId, setSelectedSceneId] = useState(SCENE_MANIFEST[0].id);
  const heroScene = SCENE_MANIFEST[0];
  const activeScene = SCENE_MANIFEST.find((s) => s.id === selectedSceneId) ?? SCENE_MANIFEST[0];

  const v1 = replayData.versions[0];
  const dispute = v1.disputes[0];
  const reportVal = dispute?.reports?.[0]?.value ?? "224";
  const primaryVal = dispute?.primary?.[0]?.value ?? "178";

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>

      <SiteNav />

      <main id="main" tabIndex={-1}>
        {/* Hero Stage */}
        <section className="hero-band" aria-labelledby="hero-title">
          <div className="shell hero-grid">
            <div className="hero-copy">
              <span className="hero-tag">
                <span className="hero-tag-dot" aria-hidden="true" />
                <span>ModelVerse 1.0 RC2 · The Decision Factory</span>
              </span>

              <h1 className="hero-headline" id="hero-title">
                THINK
                <br />
                TOGETHER.
              </h1>

              <p className="hero-sub">
                Six configured model seats. One accountable decision.
              </p>

              <p className="hero-desc">
                ModelVerse turns independent AI perspectives and cited primary evidence into decisions
                you can inspect, challenge, and reopen. This public showcase replays a captured
                synthetic investigation (3 recorded seats across 2 model families) — no API key needed.
              </p>

              <div className="hero-actions">
                <a className="btn btn-primary" href="#replay">
                  <span>Explore the council</span>
                  <ArrowRight size={16} aria-hidden="true" />
                </a>
                <a className="btn" href="#setup">
                  Local setup &amp; GitHub
                </a>
              </div>
            </div>

            <div className="hero-stage-wrap">
              <ScenePlayer scene={heroScene} priority />
            </div>
          </div>
        </section>

        {/* Decision Factory Storyboard */}
        <section className="band" id="factory" aria-labelledby="factory-heading">
          <div className="shell">
            <div className="section-header">
              <div>
                <h2 className="section-title" id="factory-heading">
                  How a decision gets built
                </h2>
                <p className="section-lead">
                  A factory assembling accountable decisions — not manufacturing robots. Step through
                  each illustrative stage, then inspect the real recorded evidence underneath.
                </p>
              </div>
            </div>

            <div className="story-layout">
              <div className="story-stepper" role="tablist" aria-label="Decision Factory scenes">
                {SCENE_MANIFEST.map((scene) => {
                  const selected = scene.id === activeScene.id;
                  return (
                    <button
                      key={scene.id}
                      type="button"
                      role="tab"
                      className="step-btn"
                      aria-selected={selected}
                      onClick={() => setSelectedSceneId(scene.id)}
                    >
                      <span className="step-code">{scene.code}</span>
                      <span>
                        <span className="step-title">
                          {scene.title}
                        </span>
                        <span className="step-meaning">{scene.meaning}</span>
                      </span>
                    </button>
                  );
                })}
              </div>

              <div>
                <ScenePlayer scene={activeScene} />
                <div className="story-detail-bar">
                  <p>
                    <strong>Stage {activeScene.code}:</strong> {activeScene.meaning}
                  </p>
                  <a className="btn btn-sm" href={activeScene.evidenceHref}>
                    {activeScene.evidenceLabel}
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Agreement vs Corroboration */}
        <section className="band" id="evidence" aria-labelledby="evidence-heading">
          <div className="shell">
            <div className="section-header">
              <div>
                <h2 className="section-title" id="evidence-heading">
                  Agreement is not corroboration
                </h2>
                <p className="section-lead">
                  Two separate reports echoed the same bulletin for Aster. Quorum deduplicated their
                  origin so one repeated claim could not outweigh an independent lab measurement.
                </p>
              </div>
            </div>

            <div className="evidence-pair">
              <article className="metric-panel lavender-panel">
                <span className="metric-kicker">S1 + S2 · 2 reports, 1 shared origin</span>
                <div className="metric-value">
                  {reportVal}
                  <span className="metric-unit">jobs/hour</span>
                </div>
                <p style={{ margin: 0, fontSize: "0.92rem" }}>
                  Both secondary briefs republished <strong>OmniScale Bulletin Q3</strong>.
                  Counted once for corroboration.
                </p>
              </article>

              <article className="metric-panel accent-panel">
                <span className="metric-kicker">S3 · Independent Lab R-09 (primary)</span>
                <div className="metric-value">
                  {primaryVal}
                  <span className="metric-unit">jobs/hour</span>
                </div>
                <p style={{ margin: 0, fontSize: "0.92rem" }}>
                  Measured directly under a 48-hour fixed workload — below the 200 jobs/hour floor,
                  so Aster was excluded. Later, S4 measured Bram at 192 jobs/hour and reopened v1.
                </p>
              </article>
            </div>
          </div>
        </section>

        {/* Recorded Replay Workbench */}
        <RecordedReplay data={replayData} />

        {/* Verification & Local Setup */}
        <section className="band" id="setup" aria-labelledby="setup-heading">
          <div className="shell">
            <div className="section-header">
              <div>
                <h2 className="section-title" id="setup-heading">
                  Verification scope &amp; local setup
                </h2>
                <p className="section-lead">
                  Public hosting remains read-only (G7 multi-user live inference stays on hold).
                  Run the full FastAPI + SQLite + Irys Blackboard workspace locally on loopback.
                </p>
              </div>
            </div>

            <div className="verify-grid">
              <article className="metric-panel">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <ShieldCheck size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
                  <h3 style={{ margin: 0, fontFamily: "var(--mv-font-display)" }}>
                    Deterministic Quorum Suite
                  </h3>
                </div>
                <div className="metric-value">
                  {replayData.quorumSuite.passed}/{replayData.quorumSuite.total}
                  <span className="metric-unit">
                    ({replayData.quorumSuite.holdoutPassed}/{replayData.quorumSuite.holdoutTotal} holdout)
                  </span>
                </div>
                <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--mv-muted)" }}>
                  Hard-constraint violations: {replayData.quorumSuite.hardConstraintViolations}.
                  Separate from live model runs: the recorded one-case comparison selected Bram across
                  all four modes and does not establish statistical accuracy superiority.
                </p>
              </article>

              <article className="metric-panel">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Layers size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
                  <h3 style={{ margin: 0, fontFamily: "var(--mv-font-display)" }}>
                    Run locally (no public keys)
                  </h3>
                </div>
                <pre className="code-block">
{`git clone https://github.com/PrathamKapoor/ModelVerse.git
cd ModelVerse
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.lock.txt
.\\.venv\\Scripts\\python.exe scripts\\install_blackboard.py
.\\.venv\\Scripts\\python.exe -m modelverse`}
                </pre>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                  <a
                    className="btn btn-sm"
                    href="https://github.com/PrathamKapoor/ModelVerse"
                    target="_blank"
                    rel="noreferrer"
                  >
                    <span>Open repository</span>
                    <ExternalLink size={13} aria-hidden="true" />
                  </a>
                </div>
              </article>
            </div>
          </div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="shell footer-row">
          <span>ModelVerse 1.0 RC2 · Recorded synthetic procurement · Read-only public replay</span>
          <a href="#top">Back to top</a>
        </div>
      </footer>
    </>
  );
}

export default App;
