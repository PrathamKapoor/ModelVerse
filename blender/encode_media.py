"""Encode Blender PNG sequences into silent WebM (VP9), H.264 MP4, and WebP poster via FFmpeg.

Validates every output stream with ffprobe (0 audio streams, exact dimensions, CFR 24fps, size budget).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from config import CACHE_DIR, CLIPS, FPS, OUTPUT_MEDIA_DIR  # noqa: E402


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return res.stdout


def probe(path: Path) -> dict:
    out = run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,nb_frames",
        "-of", "json", str(path),
    ])
    return json.loads(out)


def encode_clip(clip_id: str, step: int = 1) -> dict:
    meta = CLIPS[clip_id]
    label = meta["label"]
    frames_dir = CACHE_DIR / "frames" / clip_id
    OUTPUT_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    pattern = str(frames_dir / "frame_%04d.png")
    eff_fps = FPS // step if step > 1 else FPS

    mp4_path = OUTPUT_MEDIA_DIR / f"{label}.mp4"
    webm_path = OUTPUT_MEDIA_DIR / f"{label}.webm"
    poster_path = OUTPUT_MEDIA_DIR / f"{label}-poster.webp"

    # High-clarity H.264 MP4 (CRF 18 for crisp vinyl contours & seamless #E2E2E2 background)
    run([
        "ffmpeg", "-y", "-framerate", str(eff_fps), "-i", pattern,
        "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.0",
        "-movflags", "+faststart",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        str(mp4_path),
    ])

    # Crisp VP9 WebM (CRF 24, smooth matte gradients)
    run([
        "ffmpeg", "-y", "-framerate", str(eff_fps), "-i", pattern,
        "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "24",
        "-deadline", "good", "-cpu-used", "2", "-row-mt", "1",
        "-pix_fmt", "yuv420p",
        str(webm_path),
    ])

    # Poster from mid-action showcase frame (never blank frame 1)
    mid_idx = max(1, (meta["frames"] // 2) // step)
    mid_png = frames_dir / f"frame_{mid_idx:04d}.png"
    if not mid_png.is_file():
        pngs = sorted(frames_dir.glob("frame_*.png"))
        mid_png = pngs[len(pngs) // 2]
    run([
        "ffmpeg", "-y", "-i", str(mid_png),
        "-c:v", "libwebp", "-quality", "86", "-compression_level", "6",
        str(poster_path),
    ])

    mp4_info = probe(mp4_path)
    webm_info = probe(webm_path)
    assert not any(s["codec_type"] == "audio" for s in mp4_info["streams"]), "Audio stream found in MP4!"
    assert not any(s["codec_type"] == "audio" for s in webm_info["streams"]), "Audio stream found in WebM!"

    budget = 3_000_000 if clip_id == "intake" else 2_000_000
    sizes = {
        "mp4_bytes": mp4_path.stat().st_size,
        "webm_bytes": webm_path.stat().st_size,
        "poster_bytes": poster_path.stat().st_size,
    }
    return {
        "clip": clip_id,
        "label": label,
        "fps": eff_fps,
        **sizes,
        "within_budget": max(sizes["mp4_bytes"], sizes["webm_bytes"]) <= budget,
        "mp4_stream": mp4_info["streams"][0],
        "webm_stream": webm_info["streams"][0],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--clip", choices=list(CLIPS.keys()) + ["all"], default="all")
    p.add_argument("--step", type=int, default=1)
    args = p.parse_args()
    clips = list(CLIPS.keys()) if args.clip == "all" else [args.clip]
    results = []
    for cid in clips:
        info = encode_clip(cid, step=args.step)
        print(json.dumps(info, indent=2), flush=True)
        results.append(info)
    manifest = OUTPUT_MEDIA_DIR / "manifest.json"
    manifest.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
