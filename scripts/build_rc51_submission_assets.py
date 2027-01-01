"""Generate authentic ModelVerse 1.0 RC5.1 binary submission deliverables:
- submission/ModelVerse-RC5.1-Pitch.pptx
- submission/ModelVerse-RC5.1-Pitch.pdf
- submission/ModelVerse-RC5.1-Offline-Replay.zip
- submission/ModelVerse-RC5.1-Submission-Kit.zip
- submission/SHA256SUMS.txt
"""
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
PPTX_OUT = SUB / "ModelVerse-RC5.1-Pitch.pptx"
PDF_OUT = SUB / "ModelVerse-RC5.1-Pitch.pdf"
OFFLINE_ZIP = SUB / "ModelVerse-RC5.1-Offline-Replay.zip"
KIT_ZIP = SUB / "ModelVerse-RC5.1-Submission-Kit.zip"
SUMS_OUT = SUB / "SHA256SUMS.txt"

CANVAS = RGBColor(0xE2, 0xE2, 0xE2)
SURFACE = RGBColor(0xF5, 0xF5, 0xF5)
INK = RGBColor(0x17, 0x17, 0x17)
MUTED = RGBColor(0x50, 0x50, 0x56)
LAVENDER = RGBColor(0xDC, 0xD0, 0xFF)
VIOLET = RGBColor(0x73, 0x50, 0xC2)

SLIDES = [
    {
        "kicker": "MODELVERSE 1.0 RC5.1 · IRYS PROVE & BUILD",
        "title": "Decisions that stay accountable\nwhen evidence changes.",
        "bullets": [
            "Core wedge: technical procurement & engineering reliability reviews where quotes, specs, and lab reports contradict.",
            "Problem: duplicated reports masquerade as corroboration, and approved decisions drift silently after conflicting evidence arrives.",
            "ModelVerse binds every verdict to exact locators, independent origins, Decimal constraints, and versioned human review.",
        ],
        "img": ROOT / "evidence" / "rc51-screenshots" / "rc51-hero-1440.png",
    },
    {
        "kicker": "PROVENANCE & ORIGIN DEDUPLICATION · U-R5-03",
        "title": "Four sources.\nThree independent roots.",
        "bullets": [
            "Evidence Origin Graph collapses S1 and S2 into one shared OmniScale Bulletin Q3 origin (counted 1x, never 2x).",
            "S3 (Lab R-09 primary) and S4 (primary re-test) are tracked separately with exact SHA-256 hashes and passage inspection.",
            "Real pdfplumber PDF tables establish hard constraints directly (A=80 pass, B=200 fail against cap 100 -> selected A).",
        ],
        "img": ROOT / "evidence" / "rc51-screenshots" / "rc51-origin-graph-1440.png",
    },
    {
        "kicker": "LIVING DECISION & REOPENING · E-R5-01 / E-R5-07",
        "title": "Bram: 212 -> 192 jobs/hr\nagainst a 200 floor.",
        "bullets": [
            "v1 approved at 212 jobs/hr (Irys rev 67). When S4 measured 192, decision flipped to Unresolved / Approval blocked.",
            "Prior approval remains preserved as history. Stale approval & disputed Blackboard custody both fail closed with HTTP 409.",
            "Manifest v2.0 binds constraints, structured rows, exact passages, and all artifacts; nested content.digest is recomputed.",
        ],
        "img": ROOT / "evidence" / "rc51-screenshots" / "rc51-ruler-1440.png",
    },
    {
        "kicker": "ENGINEERING CLOSURE & LIVE EVALUATION · E-R5-04 / E-R5-13",
        "title": "96/96 stress matrix.\nLive 6-case NVIDIA evaluation.",
        "bullets": [
            "132/132 pytest (MODELVERSE_LIVE_MCP=1, 0 skipped), CI 53152407390 3/3 green, 96/96 numeric matrix (up from 36/96).",
            "Live 6-case free NVIDIA eval ($0.00, human_annotated=0): deterministic_quorum 6/6 (0 calls); single_live 5/6 (1 false advance on CH05 duplicate DOI); adaptive_live 3/6 (0 calls CH01/03/04, 0 false advances); council_live 0/6 (partial).",
            "Duplicate effective model families deduplicate (A,A,B -> 1-1 tie abstains). Atomic SQLite outbox ack + run CAS.",
        ],
        "img": ROOT / "evidence" / "rc51-screenshots" / "rc51-archive-1440.png",
    },
    {
        "kicker": "RELEASE, FALLBACK & HONEST SCOPE",
        "title": "Live replay ready.\nLocal council verifiable today.",
        "bullets": [
            "Live public replay: https://modelverse-rc51.vercel.app/ (read-only, zero keys, 6 widths + 200% zoom, FCP 296ms).",
            "Preserved fallbacks: modelverse-rc4.vercel.app, modelverse-rc3.vercel.app, GitHub Pages RC1 untouched.",
            "Branch modelverse-rc5.1 @ bd31ebf. G7 public multi-user inference remains HOLD. Root LICENSE & portal submit await owner.",
        ],
        "img": ROOT / "evidence" / "rc51-screenshots" / "rc51-mobile-390.png",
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
        tf = bar.text_frame
        p = tf.paragraphs[0]
        p.text = f"{spec['kicker']}   ·   SLIDE {idx} / {len(SLIDES)}"
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = VIOLET

        tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.85), Inches(6.2), Inches(1.55))
        tf_t = tb_t.text_frame
        tf_t.word_wrap = True
        pt = tf_t.paragraphs[0]
        pt.text = spec["title"]
        pt.font.size = Pt(28)
        pt.font.bold = True
        pt.font.color.rgb = INK

        tb_b = slide.shapes.add_textbox(Inches(0.6), Inches(2.65), Inches(6.0), Inches(4.1))
        tf_b = tb_b.text_frame
        tf_b.word_wrap = True
        for b_i, bullet in enumerate(spec["bullets"]):
            pb = tf_b.paragraphs[0] if b_i == 0 else tf_b.add_paragraph()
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
        pf.text = "ModelVerse 1.0 RC5.1  ·  PrathamKapoor/ModelVerse  ·  modelverse-rc51.vercel.app"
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
            words = bullet.split()
            lines, cur = [], ""
            for word in words:
                cand = (cur + " " + word).strip()
                if len(cand) > 64:
                    lines.append(cur)
                    cur = word
                else:
                    cur = cand
            if cur:
                lines.append(cur)
            for l_i, line in enumerate(lines):
                prefix = "•  " if l_i == 0 else "   "
                c.drawString(0.6 * inch, by, prefix + line)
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
        c.drawString(0.6 * inch, 0.35 * inch, "ModelVerse 1.0 RC5.1  ·  PrathamKapoor/ModelVerse  ·  modelverse-rc51.vercel.app")
        c.showPage()
    c.save()


def build_zips_and_sums() -> None:
    replay_dir = SUB / "replay"
    with zipfile.ZipFile(OFFLINE_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(replay_dir.rglob("*")):
            if p.is_file() and "_mem" not in p.parts:
                zf.write(p, arcname=p.relative_to(replay_dir).as_posix())

    kit_files = [
        SUB / "ModelVerse-RC5.1-Pitch.pptx",
        SUB / "ModelVerse-RC5.1-Pitch.pdf",
        SUB / "ModelVerse-RC5.1-Offline-Replay.zip",
        SUB / "ModelVerse-RC5.1-Demo-90s.mp4",
        SUB / "ModelVerse-RC5.1-Fallback-30s.mp4",
        SUB / "ModelVerse-RC5.1-Thumbnail.png",
        SUB / "PORTAL-DRAFT.md",
        SUB / "JUDGE-GUIDE.md",
        SUB / "GTM.md",
        ROOT / "RELEASE-RC51.md",
        ROOT / "docs" / "rc51-findings-ledger.md",
        ROOT / "evidence" / "rc51-challenge-report.json",
    ]
    with zipfile.ZipFile(KIT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in kit_files:
            if p.is_file():
                zf.write(p, arcname=p.name)

    targets = [
        PPTX_OUT,
        PDF_OUT,
        OFFLINE_ZIP,
        KIT_ZIP,
        SUB / "ModelVerse-RC5.1-Demo-90s.mp4",
        SUB / "ModelVerse-RC5.1-Fallback-30s.mp4",
        SUB / "ModelVerse-RC5.1-Thumbnail.png",
        SUB / "PORTAL-DRAFT.md",
        SUB / "JUDGE-GUIDE.md",
    ]
    lines = []
    for p in targets:
        if p.is_file():
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"{digest}  {p.name}")
    SUMS_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines)} checksums to {SUMS_OUT}")
    for line in lines:
        print(" ", line)


if __name__ == "__main__":
    build_pptx()
    build_pdf()
    build_zips_and_sums()
