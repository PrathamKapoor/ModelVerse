"""Shared configuration, locked palette, and RC3 quality presets for ModelVerse Decision Factory."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER_DIR = Path(__file__).resolve().parent
CACHE_DIR = ROOT / ".dissentra" / "blender_cache_rc3"
OUTPUT_MEDIA_DIR = ROOT / "web-rc2" / "public" / "media"
BLEND_FILE = BLENDER_DIR / "modelverse_factory_rc3.blend"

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
    # Soft toy belt tones (replaces dark industrial charcoal slab!)
    "belt_a": "#CFC4EC",
    "belt_b": "#DFD7F4",
    # Semantic accents strictly for geometric evidence markers (NO orange)
    "semantic_ok": "#2E7D55",
    "semantic_bad": "#A32D42",
    "cheek": "#E5C9F2",
}


def srgb_hex_to_linear(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Exact IEC 61966-2-1 sRGB hex to linear RGBA conversion for Blender Principled BSDF."""
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(rgb[0]), to_lin(rgb[1]), to_lin(rgb[2]), alpha)


PALETTE_LIN = {k: srgb_hex_to_linear(v) for k, v in PALETTE_HEX.items()}

# Compact, chunky toy-engineered straight conveyor constants (meters)
CONVEYOR_LEN = 2.60       # center-to-center between rollers (compact, sculptural!)
CONVEYOR_DEPTH = 0.96     # generous belt depth along Y
ROLLER_RADIUS = 0.23      # prominent chunky visible rollers
FOOT_HEIGHT = 0.24        # visible sturdy pillar legs grounded at Z=0
ROLLER_Z = FOOT_HEIGHT + ROLLER_RADIUS  # 0.47m center axis
BELT_TOP_Z = ROLLER_Z + ROLLER_RADIUS + 0.028  # 0.728m riding surface

# Narrative pacing upgraded to 7.0s-8.0s @ 24fps (V11)
CLIPS = {
    "intake": {"code": "A", "frames": 168, "label": "clip-a-intake"},
    "independent": {"code": "B", "frames": 168, "label": "clip-b-independent"},
    "challenge": {"code": "C", "frames": 168, "label": "clip-c-challenge"},
    "assemble": {"code": "D", "frames": 168, "label": "clip-d-assemble"},
    "reopen": {"code": "E", "frames": 192, "label": "clip-e-reopen"},
}

QUALITY = {
    "animatic": {"width": 960, "height": 540, "samples": 16},
    "desktop": {"width": 1280, "height": 720, "samples": 24},
}
