"""Shared configuration, locked palette, and hardware-aware presets for ModelVerse RC2."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER_DIR = Path(__file__).resolve().parent
CACHE_DIR = ROOT / ".dissentra" / "blender_cache"
OUTPUT_MEDIA_DIR = ROOT / "web-rc2" / "public" / "media"
BLEND_FILE = BLENDER_DIR / "modelverse_factory.blend"

FPS = 24

# Locked porcelain / lilac / violet / ink palette (sRGB hex)
PALETTE_HEX = {
    "canvas": "#E2E2E2",
    "surface": "#F5F5F5",
    "ink": "#171717",
    "grid": "#B4B4B4",
    "muted": "#55555B",
    "lavender": "#DCD0FF",
    "lilac": "#B8A2F0",
    "violet": "#8E6BD8",
    "deep_violet": "#7350C2",
    # Semantic accents strictly for geometric evidence markers (NO orange)
    "semantic_ok": "#2E7D55",
    "semantic_bad": "#9B2C3E",
}


def srgb_hex_to_linear(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Exact IEC 61966-2-1 sRGB hex to linear RGBA conversion for Blender Principled BSDF."""
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(rgb[0]), to_lin(rgb[1]), to_lin(rgb[2]), alpha)


PALETTE_LIN = {k: srgb_hex_to_linear(v) for k, v in PALETTE_HEX.items()}

# Straight conveyor physical constants (meters, Y=depth, X=flow L->R, Z=up)
CONVEYOR_LEN = 3.20       # center-to-center between rollers
CONVEYOR_DEPTH = 0.92     # belt width along Y
ROLLER_RADIUS = 0.21      # roller radius
FOOT_HEIGHT = 0.14        # feet lift housing slightly off Z=0
ROLLER_Z = FOOT_HEIGHT + ROLLER_RADIUS  # 0.35m center axis
BELT_TOP_Z = ROLLER_Z + ROLLER_RADIUS + 0.025  # 0.585m top riding surface

# Clip frame counts (24fps, crisp 5-6s loops = 120-144 frames for smooth, fast, snappy loops)
CLIPS = {
    "intake": {"code": "A", "frames": 120, "label": "clip-a-intake"},
    "independent": {"code": "B", "frames": 120, "label": "clip-b-independent"},
    "challenge": {"code": "C", "frames": 120, "label": "clip-c-challenge"},
    "assemble": {"code": "D", "frames": 120, "label": "clip-d-assemble"},
    "reopen": {"code": "E", "frames": 144, "label": "clip-e-reopen"},
}

# Quality presets calibrated for Windows ARM64 EEVEE Next
QUALITY = {
    "animatic": {"width": 960, "height": 540, "samples": 16},
    "desktop": {"width": 1280, "height": 720, "samples": 24},
    "hero": {"width": 1280, "height": 720, "samples": 48},
}
