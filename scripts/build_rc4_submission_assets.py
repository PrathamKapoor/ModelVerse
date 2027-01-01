"""Generate real ModelVerse 1.0 RC4 binary submission deliverables:
- submission/ModelVerse-RC4-Pitch.pptx (editable 5-slide widescreen deck)
- submission/ModelVerse-RC4-Pitch.pdf  (5-page widescreen PDF)
- submission/ModelVerse-RC4-Offline-Replay.zip (self-contained offline replay)
- submission/ModelVerse-RC4-Submission-Kit.zip (curated judge-facing archive)
- submission/SHA256SUMS.txt (exact SHA-256 + byte sizes for every deliverable)
"""
from __future__ import annotations

import hashlib
import json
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
PPTX_OUT = SUB / "ModelVerse-RC4-Pitch.pptx"
PDF_OUT = SUB / "ModelVerse-RC4-Pitch.pdf"
OFFLINE_ZIP = SUB / "ModelVerse-RC4-Offline-Replay.zip"
KIT_ZIP = SUB / "ModelVerse-RC4-Submission-Kit.zip"
SUMS_OUT = SUB / "SHA256SUMS.txt"

# Locked ModelVerse porcelain / lilac / violet / ink palette
CANVAS = RGBColor(0xE2, 0xE2, 0xE2)
SURFACE = RGBColor(0xF5, 0xF5, 0xF5)
INK = RGBColor(0x17, 0x17, 0x17)
MUTED = RGBColor(0x55, 0x55, 0x5B)
LAVENDER = RGBColor(0xDC, 0xD0, 0xFF)
VIOLET = RGBColor(0x73, 0x50, 0xC2)

SLIDES = [
    {
        "kicker": "MODELVERSE 1.0 RC4 · IRYS PROVE & BUILD",
        "title": "An approved decision can expire\nwhen evidence changes.",
        "bullets": [
            "Target user: campus lab coordinator comparing supplier quotes & test reports before committing a limited budget.",
            "Core pain: counting duplicated marketing claims as independent proof, and missing a contradicting lab report after approval.",
            "ModelVerse ties every verdict to exact source passages, independent provenance, deterministic limits, and versioned human review.",
        ],
        "img": ROOT / "evidence" / "rc4-browser" / "hero-1366x768.png",
    },
    {
        "kicker": "RECORDED SYNTHETIC CASE · LIVING DECISION",
        "title": "Why did this approval reopen?\n212 -> 192 jobs/hr (200 min)",
        "bullets": [
            "v1 Approved: Bram passed at 212 jobs/hr and $1,120 (<= $1,200). Aster had two reports sharing OmniScale Bulletin Q3 (224 vs 178 primary).",
            "v2 Blocked: S4 primary replication measured Bram at 192 jobs/hr. Prior approval survives intact; stale approvals return HTTP 409.",
            "Irys Blackboard 1.1.0 custody links parent approval rev 67 -> reopened rev 68 -> child rev 84 (local stdio receipt, not on-chain finality).",
        ],
        "img": ROOT / "evidence" / "rc4-browser" / "hero-1440x900.png",
    },
    {
        "kicker": "LOCAL REAL-DOCUMENT WORKFLOW · ZERO KEYS",
        "title": "Compare documents locally.\nVerify tables before calling models.",
        "bullets": [
            "Import text-layer PDFs (pypdf 7.4.2 + pdfplumber 0.11.11 bounded table & bbox extraction) with immutable SHA-256 & page/line locators.",
            "Edit structured rows, flag mixed tax basis / period / currency / peak-vs-sustained scope, and record operator corrections separately.",
            "OCR honest limit: image-only scanned PDFs return explicit HTTP 422 ('No OCR is performed'); zero private files leave localhost without consent.",
        ],
        "img": ROOT / "evidence" / "rc4-local-browser" / "compare-documents.png",
    },
    {
        "kicker": "INDEPENDENT ORACLE & RELIABILITY · HONEST SCOPE",
        "title": "Deterministic-first routing.\nTransparent evaluation.",
        "bullets": [
            "Adaptive mode evaluates confirmed structured inputs with 0 LLM calls; model majority never overrides a failed hard constraint.",
            "100-case independent Decimal oracle (3 domains, human_annotated_count=0): Quorum 100/100 (0 false approvals) vs simulated plurality 47 false approvals.",
            "Engine: SQLite generation CAS + durable outbox + metered reservations. Historical 1-case live benchmark chose Bram in all 4 modes (3,220 vs 52,683 tokens).",
        ],
        "img": ROOT / "evidence" / "rc3-local-browser" / "measurement-dispute.png",
    },
    {
        "kicker": "RELEASE & ADOPTION PATH",
        "title": "Public replay ready.\nLocal council verifiable today.",
        "bullets": [
            "Public static replay: read-only, zero keys, version-bound JSON/Memo exports. G7 public multi-user live inference intentionally remains HOLD.",
            "Pilot hypothesis (no invented ROI): campus lab quote reviews tracking review time, duplicate-source catches, corrections, and post-review reversals.",
            "Reproduce locally: git checkout modelverse-rc4 · python -m modelverse (http://127.0.0.1:8765) · RC3 live fallback preserved untouched.",
        ],
        "img": ROOT / "evidence" / "rc4-browser" / "hero-390x844.png",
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

        # Lavender top header strip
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

        # Title
        tb_title = slide.shapes.add_textbox(Inches(0.6), Inches(0.85), Inches(6.9), Inches(1.5))
        tf_t = tb_title.text_frame
        tf_t.word_wrap = True
        pt = tf_t.paragraphs[0]
        pt.text = spec["title"]
        pt.font.size = Pt(30)
        pt.font.bold = True
        pt.font.color.rgb = INK

        # Bullets
        tb_b = slide.shapes.add_textbox(Inches(0.6), Inches(2.6), Inches(6.7), Inches(4.3))
        tf_b = tb_b.text_frame
        tf_b.word_wrap = True
        for b_i, line in enumerate(spec["bullets"]):
            pb = tf_b.paragraphs[0] if b_i == 0 else tf_b.add_paragraph()
            pb.text = f"▪  {line}"
            pb.font.size = Pt(16)
            pb.font.color.rgb = INK
            pb.space_after = Pt(18)

        # Screenshot panel on right
        img_path = spec["img"]
        if img_path.is_file():
            frame = slide.shapes.add_shape(1, Inches(7.55), Inches(1.0), Inches(5.25), Inches(5.6))
            frame.fill.solid()
            frame.fill.fore_color.rgb = SURFACE
            frame.line.color.rgb = INK
            frame.line.width = Pt(1.25)
            # Fit inside 5.0 x 5.3 preserving aspect ratio
            slide.shapes.add_picture(str(img_path), Inches(7.68), Inches(1.25), width=Inches(5.0))

    prs.save(str(PPTX_OUT))


def build_pdf() -> None:
    w, h = 13.333 * inch, 7.5 * inch
    c = canvas.Canvas(str(PDF_OUT), pagesize=(w, h))
    for idx, spec in enumerate(SLIDES, start=1):
        c.setFillColor(HexColor("#E2E2E2"))
        c.rect(0, 0, w, h, stroke=0, fill=1)

        c.setFillColor(HexColor("#DCD0FF"))
        c.setStrokeColor(HexColor("#171717"))
        c.rect(0, h - 0.55 * inch, w, 0.55 * inch, stroke=1, fill=1)
        c.setFillColor(HexColor("#7350C2"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(0.55 * inch, h - 0.35 * inch, f"{spec['kicker']}   ·   SLIDE {idx} / {len(SLIDES)}")

        c.setFillColor(HexColor("#171717"))
        c.setFont("Helvetica-Bold", 26)
        y = h - 1.25 * inch
        for line in spec["title"].split("\n"):
            c.drawString(0.6 * inch, y, line)
            y -= 0.42 * inch

        y -= 0.35 * inch
        c.setFont("Helvetica", 13)
        for bullet in spec["bullets"]:
            # Simple manual word wrap at ~58 chars
            words = bullet.split()
            cur = "•  "
            for word in words:
                if len(cur) + len(word) + 1 > 64:
                    c.drawString(0.6 * inch, y, cur)
                    y -= 0.24 * inch
                    cur = "   " + word
                else:
                    cur = f"{cur} {word}" if cur.strip() else word
            c.drawString(0.6 * inch, y, cur)
            y -= 0.42 * inch

        img_path = spec["img"]
        if img_path.is_file():
            c.setFillColor(HexColor("#F5F5F5"))
            c.setStrokeColor(HexColor("#171717"))
            c.rect(7.55 * inch, 0.95 * inch, 5.25 * inch, 5.55 * inch, stroke=1, fill=1)
            c.drawImage(str(img_path), 7.68 * inch, 1.1 * inch, width=5.0 * inch, height=5.2 * inch, preserveAspectRatio=True, anchor="c")

        c.showPage()
    c.save()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_zips() -> None:
    # 1) Offline self-contained replay ZIP
    replay_dir = SUB / "replay"
    with zipfile.ZipFile(OFFLINE_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(replay_dir.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(replay_dir)).replace("\\", "/"))

    # 2) Curated judge-facing Submission Kit ZIP (zero secrets, DBs, or caches)
    include_files = [
        ROOT / "README.md",
        ROOT / "THIRD_PARTY.md",
        ROOT / "DECISIONS.md",
        ROOT / "HANDOFF.md",
        ROOT / "docs" / "rc3-findings-ledger.md",
        SUB / "RC3-DEMO-SCRIPT-90S.md",
        SUB / "RC3-PORTAL-COPY.md",
        PPTX_OUT,
        PDF_OUT,
        OFFLINE_ZIP,
        ROOT / "evidence" / "rc4-benchmark-100.json",
    ]
    for extra in (SUB / "ModelVerse-RC4-Demo-90s.mp4", SUB / "ModelVerse-RC4-Fallback-30s.mp4"):
        if extra.is_file():
            include_files.append(extra)
    for shot_dir in (ROOT / "evidence" / "rc4-browser", ROOT / "evidence" / "rc3-local-browser"):
        if shot_dir.is_dir():
            for p in sorted(shot_dir.glob("*.png")):
                include_files.append(p)
    for optional in (ROOT / "RELEASE-RC4.md", ROOT / "docs" / "rc4-findings-ledger.md"):
        if optional.is_file():
            include_files.append(optional)

    with zipfile.ZipFile(KIT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        seen = set()
        for p in include_files:
            if p.is_file():
                arc = str(p.relative_to(ROOT)).replace("\\", "/")
                if arc not in seen:
                    seen.add(arc)
                    zf.write(p, arcname=arc)


def write_checksums() -> None:
    targets = [
        PPTX_OUT, PDF_OUT, OFFLINE_ZIP, KIT_ZIP,
        SUB / "ModelVerse-RC4-Demo-90s.mp4",
        SUB / "ModelVerse-RC4-Fallback-30s.mp4",
        ROOT / "fixtures" / "modelverse-rc4-oracle-100.json",
        ROOT / "evidence" / "rc4-benchmark-100.json",
    ]
    lines = []
    for p in targets:
        if p.is_file():
            lines.append(f"{sha256_file(p)}  {p.stat().st_size:>10d}  {str(p.relative_to(ROOT)).replace(chr(92), '/')}")
    SUMS_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    build_pptx()
    build_pdf()
    build_zips()
    write_checksums()
    print(json.dumps({
        "pptx_bytes": PPTX_OUT.stat().st_size,
        "pdf_bytes": PDF_OUT.stat().st_size,
        "offline_zip_bytes": OFFLINE_ZIP.stat().st_size,
        "kit_zip_bytes": KIT_ZIP.stat().st_size,
        "checksum_file": str(SUMS_OUT.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
