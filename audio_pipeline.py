#!/usr/bin/env python3
"""GeetaTalks v4 audio: fresh Hindi TTS, semantic timings, single mastering pass.

Design rules (see AUTOPILOT_RULES.md v4):
- Voice: hi-IN-MadhurNeural, an old man's soothing, weighty Hindi voice.
  hi-IN-SwaraNeural is forbidden.
- TTS lines are synthesised RAW (no EQ/compression/echo baked in per line).
  All processing happens exactly once, in master_mix().
- Mastering chain: gentle EQ + light compression on narration only,
  music bed looped/trimmed to narration + tail, faded in/out, ducked under
  the voice (sidechain), bed gain clamped, then two-pass loudnorm LAST to
  -14 LUFS / TP <= -1.5 dBTP. Nothing (no limiter) runs after loudnorm.
  The measured output is asserted; out-of-tolerance fails loudly.
- No aecho, no 8.5 kHz lowpass (both dulled the voice in v3).
- Timings are semantic: derived from actual per-line durations + pauses,
  never from proportional percentages of total duration.

CLI:
    python3 audio_pipeline.py tts <lines.txt> <out_dir> [--pause 0.45]
    python3 audio_pipeline.py master <narration.wav> <bed.wav> <out.wav> [--tail 1.5]
    python3 audio_pipeline.py timings <dur_s> [<dur_s> ...] [--pause 0.45] [--tail 1.5]

Pure helpers import without edge_tts installed; edge_tts is imported lazily
inside the synthesis functions only.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import subprocess
import sys

VOICE_NAME = "hi-IN-MadhurNeural"
VOICE_RATE = "+2%"
VOICE_PITCH = "-8Hz"
FORBIDDEN_VOICES = {"hi-IN-SwaraNeural"}

# Gentle, single-pass narration chain. Applied ONCE, in master_mix only.
NARRATION_EQ_FILTER = (
    "highpass=f=70,"
    "equalizer=f=150:t=q:w=1.0:g=1.5,"
    "equalizer=f=3000:t=q:w=1.2:g=1.0,"
    "acompressor=threshold=-20dB:ratio=2:attack=20:release=200"
)

MUSIC_BELOW_VOICE_DB = -22.0
BED_GAIN_MIN_DB = -30.0   # clamp: a quiet bed is never boosted into audibility artefacts
BED_GAIN_MAX_DB = 6.0     # clamp: a loud bed is always pulled down to target
TARGET_LUFS = -14.0
TARGET_TP = -1.5
LUFS_TOLERANCE = 0.5
TP_TOLERANCE = 0.05       # measurement rounding only; spec is TP <= -1.5 dBTP
SAMPLE_RATE = 48000

TARGET_FPS = 24
TYPICAL_MIN_DURATION_S = 28.0
TYPICAL_MAX_DURATION_S = 55.0
MAX_DURATION_S = 59.5
ENDING_TAIL_S = 1.5
DEFAULT_PAUSE_S = 0.45

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


# ---------------------------------------------------------------- pure helpers

def validate_voice(voice: str) -> str:
    if voice in FORBIDDEN_VOICES or voice != VOICE_NAME:
        raise ValueError(
            f"Voice {voice!r} is forbidden by GeetaTalks v4 rules. "
            f"Always use {VOICE_NAME!r} (pitch={VOICE_PITCH}, rate={VOICE_RATE})."
        )
    return voice


def validate_duration(duration_s: float, *, what: str = "Duration") -> float:
    dur = float(duration_s)
    if not math.isfinite(dur) or dur <= 0:
        raise ValueError(f"{what} must be positive, got {duration_s!r}.")
    if dur > MAX_DURATION_S:
        raise ValueError(
            f"{what} {dur:.2f}s exceeds the {MAX_DURATION_S:.1f}s hard limit. "
            "Tighten the script naturally; never stretch speech or pad dead air."
        )
    return dur


def parse_lines_text(text: str) -> list[str]:
    """Parse a narration lines file: one Devanagari line per row.

    Blank rows and rows starting with '#' are ignored. Every spoken line
    must contain Devanagari; romanised Hindi is rejected so pronunciation
    stays correct and on-screen captions match what is spoken.
    """
    lines: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not _DEVANAGARI.search(line):
            raise ValueError(
                f"Line {lineno} has no Devanagari: {line!r}. "
                "Write narration lines in Devanagari script."
            )
        lines.append(line)
    if not lines:
        raise ValueError("No narration lines found (file empty or all comments).")
    return lines


def semantic_line_timings(
    durations_s: list[float],
    texts: list[str] | None = None,
    pause_s: float = DEFAULT_PAUSE_S,
    tail_s: float = ENDING_TAIL_S,
) -> dict:
    """Build semantic (meaning-based) timings from real per-line durations.

    Each visual beat/caption is anchored to the line it illustrates:
    start/end come from measured speech + the pause after the line,
    never from a percentage of the total.
    """
    if not durations_s:
        raise ValueError("durations_s must not be empty.")
    if texts is not None and len(texts) != len(durations_s):
        raise ValueError("texts and durations_s must have the same length.")
    pause = max(0.0, float(pause_s))
    tail = max(0.0, float(tail_s))
    lines = []
    cursor = 0.0
    for i, dur in enumerate(durations_s):
        dur = float(dur)
        if dur <= 0:
            raise ValueError(f"Line {i + 1} duration must be positive, got {dur}.")
        start = cursor
        end = start + dur
        is_last = i == len(durations_s) - 1
        pause_after = 0.0 if is_last else pause
        entry = {
            "index": i + 1,
            "start_s": round(start, 3),
            "end_s": round(end, 3),
            "duration_s": round(dur, 3),
            "pause_after_s": round(pause_after, 3),
            "start_frame": int(round(start * TARGET_FPS)),
            "end_frame": int(round(end * TARGET_FPS)),
        }
        if texts is not None:
            entry["text"] = texts[i]
        lines.append(entry)
        cursor = end + pause_after
    narration_s = cursor
    total_s = narration_s + tail
    validate_duration(total_s, what="Total duration (narration + tail)")
    return {
        "fps": TARGET_FPS,
        "pause_s": pause,
        "ending_tail_s": tail,
        "narration_duration_s": round(narration_s, 3),
        "total_duration_s": round(total_s, 3),
        "total_frames": int(round(total_s * TARGET_FPS)),
        "within_typical_range": TYPICAL_MIN_DURATION_S <= narration_s <= TYPICAL_MAX_DURATION_S,
        "lines": lines,
    }


def clamp_bed_gain_db(raw_gain_db: float) -> float:
    """Clamp bed gain so RMS matching can never run away in either direction."""
    return max(BED_GAIN_MIN_DB, min(BED_GAIN_MAX_DB, float(raw_gain_db)))


def bed_gain_db(voice_rms_db: float, bed_rms_db: float,
                below_voice_db: float = MUSIC_BELOW_VOICE_DB) -> float:
    return clamp_bed_gain_db((voice_rms_db + below_voice_db) - bed_rms_db)


def build_master_filter(total_s: float, bed_gain: float,
                        fade_in_s: float = 0.8, fade_out_s: float = 1.5) -> str:
    """Filter graph for the single mastering pass (before loudnorm).

    Narration: gentle EQ/compression once, padded to total duration.
    Bed (input looped by the caller): trimmed to total, gain-clamped,
    faded in/out, sidechain-ducked under the narration.
    A peak limiter tames the summed mix BEFORE loudnorm; loudnorm is last.
    """
    total_s = float(total_s)
    fade_out_start = max(0.0, total_s - fade_out_s)
    return (
        f"[0:a]{NARRATION_EQ_FILTER},apad=whole_dur={total_s:.3f},"
        f"atrim=0:{total_s:.3f},asplit=2[v][vkey];"
        f"[1:a]atrim=0:{total_s:.3f},asetpts=PTS-STARTPTS,"
        f"volume={bed_gain:.2f}dB,"
        f"afade=t=in:st=0:d={fade_in_s:.3f},"
        f"afade=t=out:st={fade_out_start:.3f}:d={fade_out_s:.3f}[bed];"
        f"[bed][vkey]sidechaincompress=threshold=0.02:ratio=4:attack=20:release=300[ducked];"
        f"[v][ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.89:level=false[pre]"
    )


def parse_loudnorm_json(stderr_text: str) -> dict:
    """Extract the loudnorm JSON block from ffmpeg stderr."""
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text, flags=re.S)
    if not matches:
        matches = re.findall(r"\{[^{}]*\"output_i\"[^{}]*\}", stderr_text, flags=re.S)
    if not matches:
        raise RuntimeError("Failed to parse loudnorm JSON stats from ffmpeg output.")
    return json.loads(matches[-1])


def assert_loudness(measured_i: float, measured_tp: float,
                    target_lufs: float = TARGET_LUFS, target_tp: float = TARGET_TP) -> None:
    """Fail loudly if the final master is out of tolerance. No silent passes."""
    if abs(float(measured_i) - target_lufs) > LUFS_TOLERANCE:
        raise RuntimeError(
            f"Master loudness {measured_i:.2f} LUFS is outside "
            f"{target_lufs:.1f} +/- {LUFS_TOLERANCE:.1f} LUFS. Re-master; do not upload."
        )
    if float(measured_tp) > target_tp + TP_TOLERANCE:
        raise RuntimeError(
            f"Master true peak {measured_tp:.2f} dBTP exceeds {target_tp:.1f} dBTP. "
            "Re-master; do not upload."
        )


# ---------------------------------------------------------------- ffmpeg utils

def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def probe_duration_s(path: str) -> float:
    proc = _run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", path,
    ])
    return float(json.loads(proc.stdout)["format"]["duration"])


def _measure_rms_db(path: str) -> float:
    proc = subprocess.run(
        ["ffmpeg", "-i", path, "-af", "astats=metadata=1:reset=0", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    matches = re.findall(r"RMS level dB:\s*(-?\d+(?:\.\d+)?|-inf)", proc.stderr)
    if not matches or matches[-1] == "-inf":
        return -60.0
    return float(matches[-1])


# ---------------------------------------------------------------- TTS

async def _synth_async(text: str, mp3_path: str, voice: str, rate: str, pitch: str) -> None:
    import edge_tts  # lazy: pure helpers must import without edge_tts installed

    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(mp3_path)


def synthesize_narration_line(text: str, out_wav: str, voice: str = VOICE_NAME,
                              rate: str = VOICE_RATE, pitch: str = VOICE_PITCH) -> str:
    """Synthesise one line RAW (no EQ/echo/compression baked in).

    Processing happens once, later, in master_mix().
    """
    validate_voice(voice)
    if not _DEVANAGARI.search(text):
        raise ValueError(f"Narration line has no Devanagari: {text!r}")
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    mp3_path = os.path.splitext(out_wav)[0] + ".raw.mp3"
    try:
        asyncio.run(_synth_async(text, mp3_path, voice, rate, pitch))
        _run([
            "ffmpeg", "-y", "-i", mp3_path,
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
            "-loglevel", "error", out_wav,
        ])
    finally:
        if os.path.exists(mp3_path):
            os.remove(mp3_path)
    return out_wav


def synthesize_lines(lines_file: str, out_dir: str, pause_s: float = DEFAULT_PAUSE_S,
                     tail_s: float = ENDING_TAIL_S, voice: str = VOICE_NAME) -> dict:
    """Synthesise every line in a Devanagari lines file.

    Writes per-line WAVs, a concatenated narration.wav (lines + pauses),
    and timings.json with semantic line timings. Returns the timings dict
    plus file paths.
    """
    validate_voice(voice)
    with open(lines_file, encoding="utf-8") as fh:
        texts = parse_lines_text(fh.read())
    os.makedirs(out_dir, exist_ok=True)

    line_files, durations = [], []
    for i, text in enumerate(texts, start=1):
        wav = os.path.join(out_dir, f"line_{i:03d}.wav")
        synthesize_narration_line(text, wav, voice=voice)
        line_files.append(wav)
        durations.append(probe_duration_s(wav))

    timings = semantic_line_timings(durations, texts=texts, pause_s=pause_s, tail_s=tail_s)
    for entry, wav in zip(timings["lines"], line_files):
        entry["file"] = os.path.basename(wav)

    # Concatenate lines with silence pauses into one narration track.
    narration_wav = os.path.join(out_dir, "narration.wav")
    inputs: list[str] = []
    for wav in line_files:
        inputs += ["-i", wav]
    parts, labels = [], []
    for i in range(len(line_files)):
        parts.append(f"[{i}:a]aresample={SAMPLE_RATE},aformat=channel_layouts=stereo[l{i}]")
        labels.append(f"[l{i}]")
        if i < len(line_files) - 1 and pause_s > 0:
            parts.append(
                f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=0:{pause_s:.3f}[p{i}]"
            )
            labels.append(f"[p{i}]")
    graph = ";".join(parts) + f";{''.join(labels)}concat=n={len(labels)}:v=0:a=1[narr]"
    _run(["ffmpeg", "-y", *inputs, "-filter_complex", graph, "-map", "[narr]",
          "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
          "-loglevel", "error", narration_wav])

    timings["voice"] = voice
    timings["narration_file"] = narration_wav
    timings_path = os.path.join(out_dir, "timings.json")
    with open(timings_path, "w", encoding="utf-8") as fh:
        json.dump(timings, fh, ensure_ascii=False, indent=2)
    timings["timings_file"] = timings_path
    return timings


# ---------------------------------------------------------------- mastering

def master_mix(narration_wav: str, music_bed_wav: str, out_wav: str,
               tail_s: float = ENDING_TAIL_S) -> dict:
    """Single mastering pass: EQ once, bed loop/trim/fade/duck, loudnorm last.

    Raises RuntimeError if the measured output is not -14 LUFS (+/-0.5)
    with true peak <= -1.5 dBTP.
    """
    narration_s = probe_duration_s(narration_wav)
    total_s = validate_duration(narration_s + max(0.0, float(tail_s)),
                                  what="Total duration (narration + tail)")
    voice_rms = _measure_rms_db(narration_wav)
    bed_rms = _measure_rms_db(music_bed_wav)
    gain = bed_gain_db(voice_rms, bed_rms)

    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    pre_wav = os.path.splitext(out_wav)[0] + ".pre_norm.wav"
    try:
        _run([
            "ffmpeg", "-y",
            "-i", narration_wav,
            "-stream_loop", "-1", "-i", music_bed_wav,  # loop bed; trimmed in graph
            "-filter_complex", build_master_filter(total_s, gain),
            "-map", "[pre]",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
            "-loglevel", "error", pre_wav,
        ])

        # Loudnorm pass 1: measure.
        p1 = subprocess.run(
            ["ffmpeg", "-y", "-i", pre_wav,
             "-af", f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:print_format=json",
             "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        stats = parse_loudnorm_json(p1.stderr)

        # Loudnorm pass 2: apply. This is the LAST processing step.
        loudnorm = (
            f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true:print_format=json"
        )
        p2 = subprocess.run(
            ["ffmpeg", "-y", "-i", pre_wav, "-af", loudnorm,
             "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", out_wav],
            capture_output=True, text=True, check=True,
        )
        out_stats = parse_loudnorm_json(p2.stderr)
        measured_i = float(out_stats["output_i"])
        measured_tp = float(out_stats["output_tp"])
        assert_loudness(measured_i, measured_tp)
    finally:
        if os.path.exists(pre_wav):
            os.remove(pre_wav)

    return {
        "voice": VOICE_NAME,
        "narration_duration_s": round(narration_s, 3),
        "total_duration_s": round(total_s, 3),
        "voice_rms_db": round(voice_rms, 2),
        "bed_rms_db": round(bed_rms, 2),
        "bed_gain_db": round(gain, 2),
        "target_lufs": TARGET_LUFS,
        "measured_lufs": measured_i,
        "measured_true_peak_dbtp": measured_tp,
        "output_file": out_wav,
    }


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GeetaTalks v4 audio pipeline.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_tts = sub.add_parser("tts", help="Synthesise Devanagari lines file to per-line WAVs + timings.json")
    p_tts.add_argument("lines_file")
    p_tts.add_argument("out_dir")
    p_tts.add_argument("--pause", type=float, default=DEFAULT_PAUSE_S)
    p_tts.add_argument("--tail", type=float, default=ENDING_TAIL_S)
    p_tts.add_argument("--voice", default=VOICE_NAME)

    p_master = sub.add_parser("master", help="Master narration + music bed to -14 LUFS")
    p_master.add_argument("narration_wav")
    p_master.add_argument("music_bed_wav")
    p_master.add_argument("out_wav")
    p_master.add_argument("--tail", type=float, default=ENDING_TAIL_S)

    p_timings = sub.add_parser("timings", help="Semantic timings from per-line durations")
    p_timings.add_argument("durations", nargs="+", type=float)
    p_timings.add_argument("--pause", type=float, default=DEFAULT_PAUSE_S)
    p_timings.add_argument("--tail", type=float, default=ENDING_TAIL_S)

    args = parser.parse_args(argv)
    try:
        if args.cmd == "tts":
            result = synthesize_lines(args.lines_file, args.out_dir,
                                      pause_s=args.pause, tail_s=args.tail, voice=args.voice)
        elif args.cmd == "master":
            result = master_mix(args.narration_wav, args.music_bed_wav, args.out_wav,
                                tail_s=args.tail)
        else:
            result = semantic_line_timings(args.durations, pause_s=args.pause, tail_s=args.tail)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"audio_pipeline: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
