"""Headless Blender 4.5 LTS render pipeline for ModelVerse 1.0 RC2 'The Decision Factory'.

Run via Store Blender launcher:
  blender-launcher.exe --background --factory-startup --python-exit-code 1 --python blender/render_pipeline.py -- --mode animatic
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bpy  # noqa: E402
from config import BLEND_FILE, CACHE_DIR, CLIPS, QUALITY  # noqa: E402
from scenes import build_clip  # noqa: E402


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["animatic", "render", "save"], default="animatic")
    p.add_argument("--clip", choices=list(CLIPS.keys()) + ["all"], default="all")
    p.add_argument("--quality", choices=list(QUALITY.keys()), default="desktop")
    p.add_argument("--step", type=int, default=1)
    p.add_argument("--max-frames", type=int, default=0, help="0 = unlimited; >0 stops after N newly rendered frames")
    p.add_argument("--status-file", type=str, default=str(CACHE_DIR / "render_status.json"))
    return p.parse_args(argv)


def write_status(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def run_animatic(clips: list[str], status_path: Path) -> None:
    q = QUALITY["animatic"]
    report = {
        "mode": "animatic",
        "blender": bpy.app.version_string,
        "engine": "BLENDER_EEVEE_NEXT",
        "resolution": f"{q['width']}x{q['height']}",
        "samples": q["samples"],
        "clips": {},
    }
    for clip_id in clips:
        scene = build_clip(clip_id, q["width"], q["height"], q["samples"])
        out_dir = CACHE_DIR / "animatic" / clip_id
        out_dir.mkdir(parents=True, exist_ok=True)
        n = CLIPS[clip_id]["frames"]
        sample_frames = sorted({1, n // 4, n // 2, (3 * n) // 4, n - 4})
        timings = []
        for f in sample_frames:
            scene.frame_set(f)
            fp = out_dir / f"f_{f:04d}.png"
            scene.render.filepath = str(fp)
            t0 = time.monotonic()
            bpy.ops.render.render(write_still=True)
            timings.append(round(time.monotonic() - t0, 2))
        if clip_id == "intake":
            BLEND_FILE.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_FILE))
        med = sorted(timings)[len(timings) // 2]
        report["clips"][clip_id] = {
            "frames": sample_frames,
            "seconds_per_frame": timings,
            "median_s": med,
            "estimated_full_s": round(med * n, 1),
        }
        write_status(status_path, report)


def run_render(clips: list[str], quality: str, step: int, max_frames: int, status_path: Path) -> None:
    q = QUALITY[quality]
    report = {
        "mode": "render",
        "quality": quality,
        "blender": bpy.app.version_string,
        "resolution": f"{q['width']}x{q['height']}",
        "samples": q["samples"],
        "clips": {},
    }
    for clip_id in clips:
        scene = build_clip(clip_id, q["width"], q["height"], q["samples"])
        out_dir = CACHE_DIR / "frames" / clip_id
        out_dir.mkdir(parents=True, exist_ok=True)
        n = CLIPS[clip_id]["frames"]
        rendered = 0
        skipped = 0
        timings = []
        t_clip = time.monotonic()
        for f in range(1, n + 1, step):
            fp = out_dir / f"frame_{f:04d}.png"
            if fp.is_file() and fp.stat().st_size > 1000:
                skipped += 1
                continue
            scene.frame_set(f)
            scene.render.filepath = str(fp)
            t0 = time.monotonic()
            bpy.ops.render.render(write_still=True)
            timings.append(time.monotonic() - t0)
            rendered += 1
            if max_frames > 0 and rendered >= max_frames:
                break
        remaining = sum(
            1 for ff in range(1, n + 1, step)
            if not ((out_dir / f"frame_{ff:04d}.png").is_file() and (out_dir / f"frame_{ff:04d}.png").stat().st_size > 1000)
        )
        report["clips"][clip_id] = {
            "total_frames": n,
            "rendered": rendered,
            "skipped": skipped,
            "remaining": remaining,
            "elapsed_s": round(time.monotonic() - t_clip, 1),
            "median_s_per_frame": round(sorted(timings)[len(timings) // 2], 2) if timings else None,
        }
        write_status(status_path, report)
        if clip_id == "intake" and remaining == 0:
            bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_FILE))


def main() -> None:
    args = parse_args()
    clips = list(CLIPS.keys()) if args.clip == "all" else [args.clip]
    status_path = Path(args.status_file)
    if args.mode == "animatic":
        run_animatic(clips, status_path)
    elif args.mode == "render":
        run_render(clips, args.quality, args.step, args.max_frames, status_path)
    else:
        build_clip("intake", QUALITY["desktop"]["width"], QUALITY["desktop"]["height"], QUALITY["desktop"]["samples"])
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_FILE))
        write_status(status_path, {"mode": "save", "blend": str(BLEND_FILE)})


if __name__ == "__main__":
    main()
