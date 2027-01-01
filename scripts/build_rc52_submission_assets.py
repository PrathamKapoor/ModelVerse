"""Generate authentic ModelVerse 1.0 RC5.2 binary submission deliverables referencing https://modelverse.prathkap.in/."""
from __future__ import annotations

import hashlib
from pathlib import Path
import zipfile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
PPTX_OUT = SUB / "ModelVerse-RC5.2-Pitch.pptx"
PDF_OUT = SUB / "ModelVerse-RC5.2-Pitch.pdf"
OFFLINE_ZIP = SUB / "ModelVerse-RC5.2-Offline-Replay.zip"
KIT_ZIP = SUB / "ModelVerse-RC5.2-Submission-Kit.zip"
SUMS_OUT = SUB / "SHA256SUMS.txt"

CANVAS = RGBColor(0xE2, 0xE2, 0xE2)
INK = RGBColor(0x17, 0x17, 0x17)
MUTED = RGBColor(0x50, 0x50, 0x56)
LAVENDER = RGBColor(0xDC, 0xD0, 0xFF)
VIOLET = RGBColor(0x73, 0x50, 0xC2)
DOMAIN = "https://modelverse.prathkap.in/"

SLIDES = [
    {
        "kicker": "MODELVERSE 1.0 RC5.2 · IRYS PROVE & BUILD",
        "title": "Decisions that stay accountable\nwhen evidence changes.",
        "bullets": [
            "Core wedge: technical procurement & engineering reliability reviews where quotes, specs, and lab reports contradict.",
            "Hero frozen verbatim; below-fold rebuilt into a sculptural 6-station Decision Factory connected by one shared state.",
            "Permanent live replay: https://modelverse.prathkap.in/ (read-only, zero keys, local FastAPI runs real documents).",
        ],
        "img": ROOT / "evidence" / "rc52-browser" / "rc52-hero-bridge-1440.png",
    },
    {
        "kicker": "STATION 02 · SHARED-ROOT MERGE GATE",
        "title": "Two reports. One origin.\nCounted once, never twice.",
        "bullets": [
            "S1 and S2 both cite OmniScale Bulletin Q3 — curved merge rails collapse them to 1x independent origin.",
            "S3 (Independent Lab R-09) stays on its own primary rail. Real pdfplumber PDF tables establish hard constraints directly.",
            "Every passage carries its exact SHA-256 hash and line/page/table locator inside the source inspector.",
        ],
        "img": ROOT / "evidence" / "rc52-browser" / "rc52-ch1-trace.png",
    },
    {
        "kicker": "STATION 04 · INDEPENDENT COUNCIL TOKENS",
        "title": "Seats are not model families.\nDuplicates cannot swarm votes.",
        "bullets": [
            "Three recorded seats span two model families (6 configured total); S2 & S3 share one vote group.",
            "Ballots deduplicate by revision effective_model/family (A,A,B -> 1-1 tie abstains).",
            "Hard constraints govern eligibility — no model majority can override a failed limit or unresolved contradiction.",
        ],
        "img": ROOT / "evidence" / "rc52-browser" / "rc52-ch3-deliberate.png",
    },
    {
        "kicker": "STATION 06 · REOPENING & MEASURED EVALUATION",
        "title": "212 -> 192 jobs/hr (200 floor).\n96/96 stress matrix · 132/132 tests.",
        "bullets": [
            "When S4 conflicted with S3, v1 approval (rev 67) stayed preserved while v2 flipped to Blocked (stale approval -> HTTP 409).",
            "Live 6-case free NVIDIA eval ($0.00, human_annotated=0): deterministic 6/6 (0 calls); single_live 5/6 (1 false advance on CH05 duplicate DOI); adaptive_live 3/6 (0 calls CH01/03/04, 0 false advances); council_live 0/6 (partial).",
            "Backend frozen verbatim: 0/8 files drifted from RC5.1. Atomic SQLite outbox ack + run CAS + Manifest v2.0.",
        ],
        "img": ROOT / "evidence" / "rc52-browser" / "rc52-ch5-reopen.png",
    },
    {
        "kicker": "PERMANENT DOMAIN & HONEST SCOPE",
        "title": "Live at modelverse.prathkap.in\nOffline & local-first.",
        "bullets": [
            "Permanent URL: https://modelverse.prathkap.in/ (attached to existing hex-sembly/modelverse-rc51, zero new projects).",
            "Verified across 7 viewports (320-1920px) + 200% zoom, 0 console/external errors, FCP 292ms, JS gzip 103.2 KB.",
            "G7 public multi-user inference remains HOLD. Root LICENSE & final portal submit await owner.",
        ],
        "img": ROOT / "evidence" / "rc52-browser" / "rc52-mobile-390.png",
    },
]


def build_pptx() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for idx, spec in enumerate(SLIDES, start=1):
        slide = prs.slides.add_slide(blank)
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = CANVAS
        bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.55))
        bar.fill.solid()
        bar.fill.fore_color.rgb = LAVENDER
        bar.line.color.rgb = INK
        bar.line.width = Pt(1)
        p = bar.text_frame.paragraphs[0]
        p.text = f"{spec['kicker']}   ·   SLIDE {idx} / {len(SLIDES)}"
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = VIOLET
        tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.85), Inches(6.2), Inches(1.55))
        tb_t.text_frame.word_wrap = True
        pt = tb_t.text_frame.paragraphs[0]
        pt.text = spec["title"]
        pt.font.size = Pt(28)
        pt.font.bold = True
        pt.font.color.rgb = INK
        tb_b = slide.shapes.add_textbox(Inches(0.6), Inches(2.65), Inches(6.0), Inches(4.1))
        tb_b.text_frame.word_wrap = True
        for b_i, bullet in enumerate(spec["bullets"]):
            pb = tb_b.text_frame.paragraphs[0] if b_i == 0 else tb_b.text_frame.add_paragraph()
            pb.text = f"•  {bullet}"
            pb.font.size = Pt(14)
            pb.font.color.rgb = INK
            pb.space_after = Pt(14)
        img_path = spec["img"]
        if img_path.is_file():
            if idx == 5:
                slide.shapes.add_picture(str(img_path), Inches(8.6), Inches(0.95), height=Inches(6.0))
            else:
                slide.shapes.add_picture(str(img_path), Inches(6.95), Inches(1.35), width=Inches(5.85))
        ft = slide.shapes.add_textbox(Inches(0.6), Inches(6.95), Inches(12.1), Inches(0.35))
        pf = ft.text_frame.paragraphs[0]
        pf.text = f"ModelVerse 1.0 RC5.2  ·  PrathamKapoor/ModelVerse  ·  {DOMAIN}"
        pf.font.size = Pt(9.5)
        pf.font.color.rgb = MUTED
    prs.save(str(PPTX_OUT))


def build_pdf() -> None:
    w, h = 13.333 * inch, 7.5 * inch
    c = canvas.Canvas(str(PDF_OUT), pagesize=(w, h))
    for idx, spec in enumerate(SLIDES, start=1):
        c.setFillColor(HexColor("#E2E2E2"))
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(HexColor("#DCD0FF"))
        c.rect(0, h - 0.55 * inch, w, 0.55 * inch, stroke=1, fill=1)
        c.setFillColor(HexColor("#7350C2"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(0.45 * inch, h - 0.35 * inch, f"{spec['kicker']}   ·   SLIDE {idx} / {len(SLIDES)}")
        c.setFillColor(HexColor("#171717"))
        c.setFont("Helvetica-Bold", 26)
        ty = h - 1.25 * inch
        for line in spec["title"].splitlines():
            c.drawString(0.6 * inch, ty, line)
            ty -= 0.42 * inch
        c.setFont("Helvetica", 12.5)
        by = h - 2.65 * inch
        for bullet in spec["bullets"]:
            words, lines, cur = bullet.split(), [], ""
            for word in words:
                cand = (cur + " " + word).strip()
                if len(cand) > 64:
                    lines.append(cur); cur = word
                else:
                    cur = cand
            if cur: lines.append(cur)
            for l_i, line in enumerate(lines):
                c.drawString(0.6 * inch, by, ("•  " if l_i == 0 else "   ") + line)
                by -= 0.25 * inch
            by -= 0.2 * inch
        img_path = spec["img"]
        if img_path.is_file():
            if idx == 5:
                c.drawImage(str(img_path), 8.6 * inch, 0.7 * inch, height=5.8 * inch, preserveAspectRatio=True, anchor="c")
            else:
                c.drawImage(str(img_path), 6.95 * inch, 1.8 * inch, width=5.85 * inch, preserveAspectRatio=True, anchor="c")
        c.setFillColor(HexColor("#505056"))
        c.setFont("Helvetica", 9.5)
        c.drawString(0.6 * inch, 0.35 * inch, f"ModelVerse 1.0 RC5.2  ·  PrathamKapoor/ModelVerse  ·  {DOMAIN}")
        c.showPage()
    c.save()


def build_zips_and_sums() -> None:
    replay_dir = SUB / "replay"
    with zipfile.ZipFile(OFFLINE_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(replay_dir.rglob("*")):
            if p.is_file() and "_mem" not in p.parts:
                zf.write(p, arcname=p.relative_to(replay_dir).as_posix())
    kit_files = [
        PPTX_OUT, PDF_OUT, OFFLINE_ZIP,
        SUB / "ModelVerse-RC5.2-Demo-90s.mp4",
        SUB / "ModelVerse-RC5.2-Fallback-30s.mp4",
        SUB / "ModelVerse-RC5.2-Thumbnail.png",
        SUB / "PORTAL-DRAFT.md", SUB / "JUDGE-GUIDE.md", SUB / "GTM.md",
        ROOT / "RELEASE-RC52.md", ROOT / "docs" / "rc51-findings-ledger.md",
        ROOT / "evidence" / "rc51-challenge-report.json",
    ]
    with zipfile.ZipFile(KIT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in kit_files:
            if p.is_file():
                zf.write(p, arcname=p.name)
    targets = [
        PPTX_OUT, PDF_OUT, OFFLINE_ZIP, KIT_ZIP,
        SUB / "ModelVerse-RC5.2-Demo-90s.mp4",
        SUB / "ModelVerse-RC5.2-Fallback-30s.mp4",
        SUB / "ModelVerse-RC5.2-Thumbnail.png",
        SUB / "PORTAL-DRAFT.md", SUB / "JUDGE-GUIDE.md",
    ]
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in targets if p.is_file()]
    SUMS_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines)} RC5.2 checksums to {SUMS_OUT}")
    for line in lines:
        print(" ", line)


if __name__ == "__main__":
    build_pptx()
    build_pdf()
    build_zips_and_sums()
