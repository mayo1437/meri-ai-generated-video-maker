#!/usr/bin/env python3
"""GeetaTalks v4 automated QA for a finished Short.

Checks (pass/fail each, exit 1 on any failure):
- ffprobe: 1080x1920, <= 59.5s, H.264 yuv420p, 24 or 30 fps, audio present.
- blackdetect: no unintended black segment >= 0.5s.
- ebur128: integrated loudness -14 LUFS (+/-0.5), true peak <= -1.5 dBTP.

Optionally writes an 8-frame contact sheet (ffmpeg tile) for the human
visual QA rounds required by AUTOPILOT_RULES.md v4. Automated QA never
replaces looking at the contact sheet / film.

Usage:
    python3 geetatalks_qa.py <video.mp4> [--contact-sheet sheet.jpg] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

from upload_youtube import ValidationError, probe_video, validate_video_probe

TARGET_LUFS = -14.0
LUFS_TOLERANCE = 0.5
TARGET_TP = -1.5
TP_TOLERANCE = 0.05
BLACK_MIN_DURATION_S = 0.5


def parse_blackdetect(stderr_text: str) -> list[dict]:
    """Parse ffmpeg blackdetect lines into [{start, end, duration}]."""
    segments = []
    for m in re.finditer(
            r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)",
            stderr_text):
        segments.append({"start_s": float(m.group(1)), "end_s": float(m.group(2)),
                         "duration_s": float(m.group(3))})
    return segments


def parse_ebur128_summary(stderr_text: str) -> dict:
    """Parse the ebur128 Summary block: integrated LUFS + true peak."""
    summary = stderr_text.rsplit("Summary:", 1)[-1]
    integrated = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", summary)
    peak = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", summary)
    if not integrated or not peak:
        raise RuntimeError("Could not parse ebur128 summary from ffmpeg output.")
    return {"integrated_lufs": float(integrated.group(1)),
            "true_peak_dbtp": float(peak.group(1))}


def evaluate_loudness(integrated_lufs: float, true_peak_dbtp: float) -> list[dict]:
    return [
        {"name": "loudness_lufs",
         "ok": abs(integrated_lufs - TARGET_LUFS) <= LUFS_TOLERANCE,
         "detail": f"{integrated_lufs:.2f} LUFS (target {TARGET_LUFS:.1f} +/- {LUFS_TOLERANCE})"},
        {"name": "true_peak",
         "ok": true_peak_dbtp <= TARGET_TP + TP_TOLERANCE,
         "detail": f"{true_peak_dbtp:.2f} dBTP (max {TARGET_TP:.1f})"},
    ]


def make_contact_sheet(video_path: str, out_path: str, duration_s: float,
                       frames: int = 8) -> str:
    """8 frames spread across the film, tiled 4x2, for visual QA."""
    fps = frames / max(duration_s, 0.1)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", video_path,
         "-vf", f"fps={fps:.4f},scale=270:480,tile=4x2:margin=8:padding=8",
         "-frames:v", "1", "-loglevel", "error", out_path],
        check=True, capture_output=True, text=True)
    return out_path


def run_qa(video_path: str, contact_sheet: str | None = None) -> dict:
    checks: list[dict] = []
    probe_summary = None
    try:
        probe_summary = validate_video_probe(probe_video(video_path))
        checks.append({"name": "ffprobe_format", "ok": True,
                       "detail": json.dumps(probe_summary)})
    except ValidationError as exc:
        checks.append({"name": "ffprobe_format", "ok": False, "detail": str(exc)})

    black = subprocess.run(
        ["ffmpeg", "-i", video_path,
         "-vf", f"blackdetect=d={BLACK_MIN_DURATION_S}:pix_th=0.10",
         "-an", "-f", "null", "-"],
        capture_output=True, text=True)
    segments = parse_blackdetect(black.stderr)
    checks.append({"name": "blackdetect", "ok": not segments,
                   "detail": "no black segments" if not segments
                             else f"black segments: {segments}"})

    ebur = subprocess.run(
        ["ffmpeg", "-i", video_path, "-vn",
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True)
    try:
        loud = parse_ebur128_summary(ebur.stderr)
        checks.extend(evaluate_loudness(loud["integrated_lufs"], loud["true_peak_dbtp"]))
    except RuntimeError as exc:
        loud = None
        checks.append({"name": "loudness_lufs", "ok": False, "detail": str(exc)})

    sheet = None
    if contact_sheet and probe_summary:
        sheet = make_contact_sheet(video_path, contact_sheet, probe_summary["duration_s"])

    return {
        "video": video_path,
        "pass": all(c["ok"] for c in checks),
        "checks": checks,
        "probe": probe_summary,
        "loudness": loud,
        "black_segments": segments,
        "contact_sheet": sheet,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GeetaTalks v4 QA checks.")
    parser.add_argument("video_path")
    parser.add_argument("--contact-sheet", help="Write an 8-frame contact sheet JPEG here.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = run_qa(args.video_path, contact_sheet=args.contact_sheet)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for check in result["checks"]:
            print(f"[{'PASS' if check['ok'] else 'FAIL'}] {check['name']}: {check['detail']}")
        if result["contact_sheet"]:
            print(f"Contact sheet: {result['contact_sheet']} (inspect it visually)")
        print("QA PASS" if result["pass"] else "QA FAIL — fix and re-render; do not upload.")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
