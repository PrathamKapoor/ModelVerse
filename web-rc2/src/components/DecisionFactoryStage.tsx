import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Clapperboard, Pause, Play, X } from "lucide-react";
import type { SceneManifestItem } from "../types/modelverse";
import { ScenePlayer } from "./ScenePlayer";

export interface FactoryChapter {
  id: string;
  num: string;
  title: string;
  kicker: string;
  summary: string;
  detail: string;
  href: string;
  hrefLabel: string;
  clipIndex?: number;
}

export const FACTORY_CHAPTERS: FactoryChapter[] = [
  {
    id: "ingest",
    num: "01",
    title: "Ingest",
    kicker: "Bounded documents enter",
    summary: "Three synthetic sources (S1–S3) arrive on the conveyor alongside hard limits.",
    detail: "Every passage keeps its exact SHA-256 hash and line/page locator before any model runs.",
    href: "#evidence",
    hrefLabel: "Inspect source roots",
    clipIndex: 0,
  },
  {
    id: "trace",
    num: "02",
    title: "Trace",
    kicker: "Shared-root merge gate",
    summary: "S1 and S2 both echo OmniScale Bulletin Q3 — they collapse to 1× origin.",
    detail: "Independent Lab R-09 (S3) stays on its own primary rail. Agreement never multiplies one bulletin.",
    href: "#evidence",
    hrefLabel: "Open origin graph",
    clipIndex: 2,
  },
  {
    id: "compare",
    num: "03",
    title: "Compare",
    kicker: "Physical constraint slots",
    summary: "Aster fails throughput (178 < 200); Cinder fails cost ($1,340 > $1,200). Bram clears both.",
    detail: "Exact Decimal arithmetic and case-sensitive SI units govern eligibility — no model overrides a limit.",
    href: "#replay-constraints",
    hrefLabel: "Open constraint matrix",
    clipIndex: 3,
  },
  {
    id: "deliberate",
    num: "04",
    title: "Deliberate",
    kicker: "Independent seats & objections",
    summary: "Three recorded seats across two model families submit isolated openings and peer objections.",
    detail: "Duplicate model families cannot outvote an independent family. Dissent stays preserved in the record.",
    href: "#replay-council",
    hrefLabel: "Read 3-column council",
    clipIndex: 1,
  },
  {
    id: "review",
    num: "05",
    title: "Review",
    kicker: "Historic v1 approval dock",
    summary: "Bram reaches the review dock at 212 jobs/hr and receives human approval (Irys rev 67).",
    detail: "Human review binds strictly to the exact v1 decision digest. Public replay is read-only.",
    href: "#replay",
    hrefLabel: "Inspect v1 dossier",
    clipIndex: 4,
  },
  {
    id: "reopen",
    num: "06",
    title: "Reopen",
    kicker: "S4 challenge splits history",
    summary: "Primary re-test S4 measures Bram at 192 jobs/hr (< 200). v1 stays preserved; v2 blocks.",
    detail: "Irys Blackboard records rev 68 challenge. Any stale approval on v1 fails closed with HTTP 409.",
    href: "#threshold-moment",
    hrefLabel: "Trigger 212 → 192",
    clipIndex: 4,
  },
];

interface Props {
  activeChapter: number;
  activeVersion: 1 | 2;
  onSelectChapter: (idx: number) => void;
  onToggleVersion: (ver: 1 | 2) => void;
  scenes: SceneManifestItem[];
}

function Roller({ cx, cy }: { cx: number; cy: number }) {
  return (
    <g transform={`translate(${cx}, ${cy})`}>
      <circle r="13" fill="#dcd0ff" stroke="#171717" strokeWidth="2.5" />
      <circle r="5" fill="#7350c2" stroke="#171717" strokeWidth="1.5" />
    </g>
  );
}

function MascotMini({ x, y, fill = "#fafafa", badge, accent = "#7350c2" }: { x: number; y: number; fill?: string; badge: string; accent?: string }) {
  return (
    <g transform={`translate(${x}, ${y})`}>
      {/* Contact shadow */}
      <ellipse cx="44" cy="78" rx="34" ry="7" fill="rgba(23,23,23,0.12)" />
      {/* Rounded porcelain ears */}
      <rect x="6" y="20" width="12" height="22" rx="6" fill={accent} stroke="#171717" strokeWidth="2.2" />
      <rect x="70" y="20" width="12" height="22" rx="6" fill={accent} stroke="#171717" strokeWidth="2.2" />
      {/* Rounded porcelain head */}
      <rect x="14" y="6" width="60" height="58" rx="18" fill={fill} stroke="#171717" strokeWidth="2.6" />
      {/* Eyes + mouth */}
      <circle cx="33" cy="30" r="3.6" fill="#171717" />
      <circle cx="55" cy="30" r="3.6" fill="#171717" />
      <circle cx="34.2" cy="28.8" r="1.1" fill="#fff" />
      <circle cx="56.2" cy="28.8" r="1.1" fill="#fff" />
      <line x1="39" y1="44" x2="49" y2="44" stroke="#171717" strokeWidth="2.2" strokeLinecap="round" />
      {/* Seat tag (widened so zero text clipping!) */}
      <rect x="-2" y="66" width="92" height="22" rx="11" fill="#24212e" />
      <text x="44" y="81" textAnchor="middle" className="fac-tag">{badge}</text>
    </g>
  );
}

function StageArt({ chapterIdx }: { chapterIdx: number }) {
  return (
    <svg
      viewBox="0 0 760 360"
      className="factory-svg"
      role="img"
      aria-labelledby="factory-svg-title factory-svg-desc"
      focusable="false"
    >
      <title id="factory-svg-title">ModelVerse interactive miniature Decision Factory — Stage {FACTORY_CHAPTERS[chapterIdx].num}: {FACTORY_CHAPTERS[chapterIdx].title}</title>
      <desc id="factory-svg-desc">{FACTORY_CHAPTERS[chapterIdx].summary}</desc>

      {/* Studio horizon grid */}
      <line x1="28" y1="308" x2="732" y2="308" stroke="#b4b4b4" strokeWidth="1.2" />
      <line x1="28" y1="54" x2="732" y2="54" stroke="#b4b4b4" strokeWidth="1" strokeDasharray="3 5" />
      <text x="36" y="40" className="fac-kicker">STATION {FACTORY_CHAPTERS[chapterIdx].num} · {FACTORY_CHAPTERS[chapterIdx].kicker.toUpperCase()}</text>

      {chapterIdx === 0 && (
        <g className="fac-scene">
          {/* Conveyor deck */}
          <rect x="70" y="232" width="620" height="32" rx="16" fill="#fafafa" stroke="#171717" strokeWidth="2.6" />
          <Roller cx={104} cy={248} />
          <Roller cx={380} cy={248} />
          <Roller cx={656} cy={248} />
          {/* Three folded porcelain source plates */}
          {[
            { x: 112, y: 118, id: "S1", sub: "224 report", bg: "#dcd0ff" },
            { x: 256, y: 102, id: "S2", sub: "224 report", bg: "#dcd0ff" },
            { x: 400, y: 118, id: "S3", sub: "Lab R-09", bg: "#e1f3e9" },
          ].map((p) => (
            <g key={p.id} transform={`translate(${p.x}, ${p.y})`}>
              <rect x="6" y="8" width="112" height="96" rx="12" fill="rgba(23,23,23,0.1)" />
              <rect width="112" height="96" rx="12" fill={p.bg} stroke="#171717" strokeWidth="2.5" />
              <rect x="14" y="14" width="38" height="22" rx="6" fill="#24212e" />
              <text x="33" y="29" textAnchor="middle" className="fac-tag">{p.id}</text>
              <line x1="16" y1="52" x2="94" y2="52" stroke="#171717" strokeWidth="2" strokeLinecap="round" opacity="0.28" />
              <line x1="16" y1="64" x2="78" y2="64" stroke="#171717" strokeWidth="2" strokeLinecap="round" opacity="0.28" />
              <text x="16" y="84" className="fac-sub">{p.sub}</text>
            </g>
          ))}
          {/* Constraint stamp gate */}
          <rect x="556" y="96" width="136" height="120" rx="14" fill="#24212e" stroke="#171717" strokeWidth="2.6" />
          <text x="624" y="124" textAnchor="middle" className="fac-tag-light">HARD LIMITS</text>
          <rect x="572" y="138" width="104" height="28" rx="6" fill="#3a354d" />
          <text x="624" y="156" textAnchor="middle" className="fac-tag">Cost &lt;= $1,200</text>
          <rect x="572" y="174" width="104" height="28" rx="6" fill="#3a354d" />
          <text x="624" y="192" textAnchor="middle" className="fac-tag">Flow &gt;= 200</text>
        </g>
      )}

      {chapterIdx === 1 && (
        <g className="fac-scene">
          {/* Curved Y-merge tracks */}
          <path d="M 192 120 C 260 120, 270 162, 336 162" fill="none" stroke="#7350c2" strokeWidth="6" strokeLinecap="round" />
          <path d="M 192 206 C 260 206, 270 162, 336 162" fill="none" stroke="#7350c2" strokeWidth="6" strokeLinecap="round" />
          <path d="M 192 272 L 548 272" fill="none" stroke="#17634d" strokeWidth="6" strokeLinecap="round" />
          <path d="M 508 162 C 556 162, 560 200, 586 200" fill="none" stroke="#7350c2" strokeWidth="6" strokeLinecap="round" />
          {/* Source tokens */}
          <rect x="74" y="96" width="118" height="48" rx="12" fill="#dcd0ff" stroke="#171717" strokeWidth="2.5" />
          <text x="133" y="125" textAnchor="middle" className="fac-title">S1 · 224</text>
          <rect x="74" y="182" width="118" height="48" rx="12" fill="#dcd0ff" stroke="#171717" strokeWidth="2.5" />
          <text x="133" y="211" textAnchor="middle" className="fac-title">S2 · 224</text>
          <rect x="74" y="248" width="118" height="48" rx="12" fill="#e1f3e9" stroke="#171717" strokeWidth="2.5" />
          <text x="133" y="277" textAnchor="middle" className="fac-title">S3 · Lab</text>
          {/* Shared merge hopper */}
          <rect x="336" y="114" width="174" height="96" rx="16" fill="#7350c2" stroke="#171717" strokeWidth="2.8" />
          <text x="423" y="148" textAnchor="middle" className="fac-tag-light">1× SHARED ORIGIN</text>
          <text x="423" y="172" textAnchor="middle" className="fac-title-light">OmniScale Q3</text>
          <text x="423" y="194" textAnchor="middle" className="fac-tag">Counted once</text>
          {/* Quorum exit gate */}
          <rect x="550" y="176" width="144" height="114" rx="16" fill="#24212e" stroke="#171717" strokeWidth="2.6" />
          <text x="622" y="218" textAnchor="middle" className="fac-title-light">Quorum</text>
          <text x="622" y="242" textAnchor="middle" className="fac-tag-light">2 independent roots</text>
          <text x="622" y="264" textAnchor="middle" className="fac-tag">in v1 corpus</text>
        </g>
      )}

      {chapterIdx === 2 && (
        <g className="fac-scene">
          {/* 3 candidate physical test slots */}
          {[
            { x: 64, name: "Aster", cost: "$1,040", flow: "178 / hr", status: "FAIL FLOW", fill: "#fce7e7", stroke: "#a22940", y: 122 },
            { x: 294, name: "Bram", cost: "$1,120", flow: "212 / hr", status: "PASS BOTH", fill: "#e1f3e9", stroke: "#17634d", y: 88 },
            { x: 524, name: "Cinder", cost: "$1,340", flow: "218 / hr", status: "FAIL COST", fill: "#fce7e7", stroke: "#a22940", y: 122 },
          ].map((c) => (
            <g key={c.name} transform={`translate(${c.x}, ${c.y})`}>
              <rect x="6" y="10" width="174" height="162" rx="16" fill="rgba(23,23,23,0.1)" />
              <rect width="174" height="162" rx="16" fill="#fafafa" stroke="#171717" strokeWidth="2.6" />
              <rect x="14" y="14" width="146" height="32" rx="8" fill={c.fill} stroke={c.stroke} strokeWidth="1.8" />
              <text x="87" y="35" textAnchor="middle" className="fac-sub" fill={c.stroke} fontWeight="700">{c.status}</text>
              <text x="87" y="76" textAnchor="middle" className="fac-title-lg">{c.name}</text>
              <text x="87" y="108" textAnchor="middle" className="fac-sub">Cost: {c.cost}</text>
              <text x="87" y="132" textAnchor="middle" className="fac-sub">Flow: {c.flow}</text>
            </g>
          ))}
        </g>
      )}

      {chapterIdx === 3 && (
        <g className="fac-scene">
          {/* Anonymized relay ring (sits cleanly beneath seat badges!) */}
          <path d="M 132 236 C 250 302, 510 302, 628 236" fill="none" stroke="#8e6bd8" strokeWidth="3.5" strokeDasharray="8 6" />
          <rect x="252" y="70" width="256" height="44" rx="22" fill="#dcd0ff" stroke="#171717" strokeWidth="2.2" />
          <text x="380" y="97" textAnchor="middle" className="fac-sub" fontWeight="700">3 recorded · 2 model families</text>
          <MascotMini x={88} y={136} badge="S1 · Ultra" accent="#7350c2" />
          <MascotMini x={336} y={136} badge="S2 · Super A" accent="#b8a2f0" />
          <MascotMini x={584} y={136} badge="S3 · Super B" accent="#b8a2f0" />
          <text x="504" y="256" textAnchor="middle" className="fac-kicker">SHARED FAMILY (1 VOTE GROUP)</text>
          <line x1="380" y1="238" x2="628" y2="238" stroke="#965600" strokeWidth="2" strokeDasharray="4 4" />
        </g>
      )}

      {chapterIdx === 4 && (
        <g className="fac-scene">
          {/* Porcelain review dock */}
          <rect x="148" y="236" width="464" height="32" rx="16" fill="#fafafa" stroke="#171717" strokeWidth="2.6" />
          <Roller cx={182} cy={252} />
          <Roller cx={578} cy={252} />
          <g transform="translate(226, 94)">
            <rect x="8" y="10" width="308" height="142" rx="16" fill="rgba(23,23,23,0.12)" />
            <rect width="308" height="142" rx="16" fill="#e1f3e9" stroke="#171717" strokeWidth="2.8" />
            <rect x="18" y="16" width="126" height="26" rx="13" fill="#17634d" />
            <text x="81" y="33" textAnchor="middle" className="fac-tag">APPROVED · v1</text>
            <text x="18" y="74" className="fac-title-lg">Bram selected</text>
            <text x="18" y="100" className="fac-sub">212 jobs/hr · $1,120 · Irys rev 67</text>
            <text x="18" y="124" className="fac-kicker">HISTORIC RECORDED APPROVAL</text>
          </g>
        </g>
      )}

      {chapterIdx === 5 && (
        <g className="fac-scene">
          {/* Preserved v1 cartridge on left */}
          <g transform="translate(56, 114)" opacity="0.88">
            <rect width="204" height="132" rx="14" fill="#e1f3e9" stroke="#17634d" strokeWidth="2.2" />
            <text x="18" y="34" className="fac-kicker" fill="#17634d">REV 67 · PRESERVED</text>
            <text x="18" y="66" className="fac-title-lg">v1 Approved</text>
            <text x="18" y="94" className="fac-sub">Bram 212 · Historic</text>
          </g>
          {/* S4 conflict arrow */}
          <path d="M 272 180 L 344 180" stroke="#a22940" strokeWidth="5" strokeLinecap="round" />
          <polygon points="342,171 360,180 342,189" fill="#a22940" />
          <rect x="278" y="138" width="76" height="26" rx="13" fill="#a22940" />
          <text x="316" y="155" textAnchor="middle" className="fac-tag">S4: 192</text>
          {/* Active blocked v2 cartridge */}
          <g transform="translate(370, 96)">
            <rect x="8" y="10" width="330" height="168" rx="16" fill="rgba(162,41,64,0.18)" />
            <rect width="330" height="168" rx="16" fill="#fce7e7" stroke="#171717" strokeWidth="2.8" />
            <rect x="18" y="16" width="150" height="26" rx="13" fill="#a22940" />
            <text x="93" y="33" textAnchor="middle" className="fac-tag">BLOCKED · v2 ACTIVE</text>
            <text x="18" y="76" className="fac-title-lg">Unresolved (192 &lt; 200)</text>
            <text x="18" y="104" className="fac-sub">Rev 68 challenge reopened v1</text>
            <rect x="18" y="122" width="212" height="28" rx="6" fill="#24212e" />
            <text x="124" y="140" textAnchor="middle" className="fac-tag">Stale v1 approval → HTTP 409</text>
          </g>
        </g>
      )}
    </svg>
  );
}

export function DecisionFactoryStage({ activeChapter, activeVersion, onSelectChapter, onToggleVersion, scenes }: Props) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [showClip, setShowClip] = useState(false);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const chapter = FACTORY_CHAPTERS[activeChapter] ?? FACTORY_CHAPTERS[0];
  const suppScene = chapter.clipIndex !== undefined ? scenes[chapter.clipIndex] : undefined;

  useEffect(() => {
    if (!isPlaying) return;
    const id = window.setInterval(() => {
      onSelectChapter((activeChapter + 1) % FACTORY_CHAPTERS.length);
    }, 3400);
    return () => window.clearInterval(id);
  }, [isPlaying, activeChapter, onSelectChapter]);

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    let next = -1;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") next = (activeChapter + 1) % FACTORY_CHAPTERS.length;
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") next = (activeChapter - 1 + FACTORY_CHAPTERS.length) % FACTORY_CHAPTERS.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = FACTORY_CHAPTERS.length - 1;
    if (next >= 0) {
      e.preventDefault();
      setIsPlaying(false);
      onSelectChapter(next);
      tabRefs.current[next]?.focus();
    }
  };

  return (
    <section className="factory-v2-band" id="factory" aria-labelledby="factory-heading">
      <div className="factory-v2-head">
        <div>
          <span className="proof-label" style={{ color: "var(--mv-deep-violet)" }}>
            A decision is not a one-time answer
          </span>
          <h2 id="factory-heading" className="section-title" style={{ marginTop: 6 }}>
            Inside the Decision Factory
          </h2>
        </div>
        <div className="factory-v2-controls">
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => { setIsPlaying(false); onSelectChapter((activeChapter - 1 + FACTORY_CHAPTERS.length) % FACTORY_CHAPTERS.length); }}
            aria-label="Previous factory chapter"
          >
            <ChevronLeft size={15} aria-hidden="true" />
            <span>Prev</span>
          </button>
          <button
            type="button"
            className={`btn btn-sm${isPlaying ? " btn-primary" : ""}`}
            aria-pressed={isPlaying}
            onClick={() => setIsPlaying((p) => !p)}
          >
            {isPlaying ? <Pause size={14} aria-hidden="true" /> : <Play size={14} aria-hidden="true" />}
            <span>{isPlaying ? "Pause" : "Step play"}</span>
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => { setIsPlaying(false); onSelectChapter((activeChapter + 1) % FACTORY_CHAPTERS.length); }}
            aria-label="Next factory chapter"
          >
            <span>Next</span>
            <ChevronRight size={15} aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="factory-v2-grid">
        {/* Slim numbered chapter rail */}
        <div
          className="factory-rail"
          role="tablist"
          aria-orientation="vertical"
          aria-label="Decision Factory chapters"
          onKeyDown={onKeyDown}
        >
          {FACTORY_CHAPTERS.map((ch, idx) => {
            const active = idx === activeChapter;
            return (
              <button
                key={ch.id}
                ref={(el) => { tabRefs.current[idx] = el; }}
                id={`factory-tab-${ch.id}`}
                type="button"
                role="tab"
                className={`fac-rail-btn${active ? " is-active" : ""}`}
                aria-selected={active}
                aria-controls="factory-stage-panel"
                tabIndex={active ? 0 : -1}
                onClick={() => { setIsPlaying(false); onSelectChapter(idx); }}
              >
                <span className="fac-rail-num">{ch.num}</span>
                <span className="fac-rail-title">{ch.title}</span>
              </button>
            );
          })}
        </div>

        {/* Sculptural miniature stage */}
        <div
          id="factory-stage-panel"
          className="factory-stage"
          role="tabpanel"
          aria-labelledby={`factory-tab-${chapter.id}`}
        >
          <StageArt chapterIdx={activeChapter} />
          {showClip && suppScene && (
            <div className="fac-clip-overlay">
              <div className="fac-clip-head">
                <span className="mono-sm">3D study · {suppScene.caption}</span>
                <button type="button" className="btn btn-sm" onClick={() => setShowClip(false)}>
                  <X size={14} aria-hidden="true" />
                  <span>Close 3D</span>
                </button>
              </div>
              <ScenePlayer scene={suppScene} />
            </div>
          )}
        </div>

        {/* Contextual station inspector */}
        <aside className="factory-inspector" aria-live="polite">
          <span className="proof-label">{chapter.num} · {chapter.kicker}</span>
          <h3 className="fac-insp-title">{chapter.title}</h3>
          <p className="fac-insp-summary">{chapter.summary}</p>
          <p className="fac-insp-detail">{chapter.detail}</p>
          <div className="fac-insp-actions">
            <a className="btn btn-sm btn-primary" href={chapter.href}>
              {chapter.hrefLabel}
            </a>
            {suppScene && (
              <button
                type="button"
                className="btn btn-sm"
                aria-pressed={showClip}
                onClick={() => setShowClip((v) => !v)}
              >
                <Clapperboard size={14} aria-hidden="true" />
                <span>{showClip ? "Hide 3D" : "3D study"}</span>
              </button>
            )}
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => onToggleVersion(activeVersion === 1 ? 2 : 1)}
            >
              <span>State: v{activeVersion}</span>
            </button>
          </div>
        </aside>
      </div>
    </section>
  );
}
