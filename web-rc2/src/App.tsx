import { useState } from "react";
import { ArrowRight, ExternalLink, Layers, ShieldCheck } from "lucide-react";
import rawReplay from "./data/replayData.json";
import { SCENE_MANIFEST } from "./data/scenes";
import type { ReplayDataset } from "./types/modelverse";
import { SiteNav } from "./components/SiteNav";
import { ScenePlayer } from "./components/ScenePlayer";
import { RecordedReplay } from "./components/RecordedReplay";

const replayData = rawReplay as unknown as ReplayDataset;
// V07: Stage A lives ONLY in the Hero! Story unfolds B -> C -> D -> E cleanly below.
const STORY_SCENES = SCENE_MANIFEST.filter((s) => s.id !== "intake");

export function App() {
  const [selectedSceneId, setSelectedSceneId] = useState(STORY_SCENES[0].id);
  const heroScene = SCENE_MANIFEST[0];
  const activeScene = STORY_SCENES.find((s) => s.id === selectedSceneId) ?? STORY_SCENES[0];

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

      <main id="main" tabIndex={-1} className="arch-frame">
        {/* V01 / V02 / V03: Frameless Editorial Hero Grid — unified judge hook */}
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

        {/* Joined Architectural Proof Metadata Strip */}
        <section className="proof-strip" aria-label="Recorded investigation metadata">
          <div className="proof-cell proof-span-4">
            <span className="proof-label">Workspace / replay</span>
            <span className="proof-val">6 configured seats · 3 recorded (2 families)</span>
          </div>
          <div className="proof-cell proof-span-3">
            <span className="proof-label">Living decision</span>
            <span className="proof-val">v1 Approved → v2 Blocked</span>
          </div>
          <div className="proof-cell proof-span-3">
            <span className="proof-label">Deterministic Quorum</span>
            <span className="proof-val">
              {replayData.quorumSuite.passed}/{replayData.quorumSuite.total} ({replayData.quorumSuite.holdoutPassed}/{replayData.quorumSuite.holdoutTotal} holdout)
            </span>
          </div>
          <div className="proof-cell proof-span-2">
            <span className="proof-label">Public mode</span>
            <span className="proof-val">Read-only · No key</span>
          </div>
        </section>

        {/* V07: Continuous Unfolding Narrative (B -> C -> D -> E, no duplicated Hero Clip A!) */}
        <section className="story-band" id="factory" aria-labelledby="factory-heading">
          <div className="story-intro-cell">
            <div className="story-intro-left">
              <h2 className="section-title" id="factory-heading">
                How a decision gets assembled
              </h2>
              <p className="section-lead">
                Stage A sits at intake above. Continue along the line to inspect independent openings,
                origin deduplication, hard-constraint fit, and immutable reopening on Irys Blackboard.
              </p>
            </div>
            <div className="story-intro-right">
              <span className="proof-label" style={{ color: "#362f4b" }}>Design principle</span>
              <p style={{ margin: "6px 0 0", fontWeight: 600, fontSize: "0.95rem", color: "var(--mv-ink)" }}>
                Agreement is never enough on its own. Primary evidence and hard limits govern every verdict.
              </p>
            </div>
          </div>

          <div className="story-rails-cell" role="tablist" aria-label="Decision Factory chapters">
            {STORY_SCENES.map((scene) => {
              const selected = scene.id === activeScene.id;
              return (
                <button
                  key={scene.id}
                  type="button"
                  role="tab"
                  className="story-step-btn"
                  aria-selected={selected}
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

          <div className="story-stage-cell">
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

        {/* Evidence Comparison (Joined Asymmetric Architectural Cells) */}
        <section className="evidence-band" id="evidence" aria-labelledby="evidence-heading">
          <div className="ev-head-cell">
            <h2 className="section-title" id="evidence-heading" style={{ fontSize: "clamp(1.65rem, 2.8vw, 2.35rem)" }}>
              Two reports. One origin.
            </h2>
            <p className="section-lead">
              Two secondary briefs republished the same claim for Aster. Quorum deduplicated their root
              before comparing against independent lab testing.
            </p>
          </div>
          <div className="ev-dup-cell">
            <span className="metric-kicker">S1 + S2 · 2 reports, 1 origin</span>
            <div className="metric-value">
              {reportVal}
              <span className="metric-unit">jobs/hr</span>
            </div>
            <p style={{ margin: 0, fontSize: "0.9rem" }}>
              Both cited <strong>OmniScale Bulletin Q3</strong>. Counted once toward corroboration.
            </p>
          </div>
          <div className="ev-prim-cell">
            <span className="metric-kicker">S3 · Independent Lab R-09 (primary)</span>
            <div className="metric-value">
              {primaryVal}
              <span className="metric-unit">jobs/hr</span>
            </div>
            <p style={{ margin: 0, fontSize: "0.9rem" }}>
              Measured directly below the 200 floor, excluding Aster. Later, S4 measured Bram at 192 and reopened v1.
            </p>
          </div>
        </section>

        {/* Real Read-Only Replay Workbench */}
        <RecordedReplay data={replayData} />

        {/* Verification & Local Setup */}
        <section className="verify-band" id="setup" aria-labelledby="setup-heading">
          <div className="verify-left">
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <ShieldCheck size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
              <span className="proof-label" style={{ color: "var(--mv-ink)" }}>Qualification &amp; limits</span>
            </div>
            <h2 className="section-title" id="setup-heading" style={{ fontSize: "clamp(1.6rem, 2.6vw, 2.25rem)" }}>
              Read-only publicly. Full council locally.
            </h2>
            <p className="section-lead">
              G7 multi-user hosted inference remains HOLD. All four strategies in the recorded one-case
              comparison selected Bram; the {replayData.quorumSuite.passed}/{replayData.quorumSuite.total} deterministic suite is separate and covers {replayData.quorumSuite.holdoutTotal} holdout cases with {replayData.quorumSuite.hardConstraintViolations} hard-constraint violations.
            </p>
          </div>

          <div className="verify-right">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Layers size={18} aria-hidden="true" color="var(--mv-deep-violet)" />
              <h3 style={{ margin: 0, fontFamily: "var(--mv-font-display)", fontSize: "1.15rem" }}>
                Run the local loopback workspace
              </h3>
            </div>
            <pre className="code-block">
{`git clone https://github.com/PrathamKapoor/ModelVerse.git
cd ModelVerse
git checkout modelverse-rc3
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.lock.txt
.\\.venv\\Scripts\\python.exe scripts\\install_blackboard.py
.\\.venv\\Scripts\\python.exe -m modelverse   # http://127.0.0.1:8765`}
            </pre>
            <div>
              <a
                className="btn btn-sm"
                href="https://github.com/PrathamKapoor/ModelVerse"
                target="_blank"
                rel="noreferrer"
              >
                <span>Open GitHub repository</span>
                <ExternalLink size={13} aria-hidden="true" />
              </a>
            </div>
          </div>
        </section>

        <footer className="site-footer">
          <div className="footer-row">
            <span>ModelVerse 1.0 RC3 · Recorded synthetic procurement · Read-only public replay</span>
            <a href="#top">Back to top</a>
          </div>
        </footer>
      </main>
    </>
  );
}

export default App;
