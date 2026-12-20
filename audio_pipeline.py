#!/usr/bin/env python3
"""GeetaTalks audio synthesis & mastering helper.

Enforces the permanent GeetaTalks sound rules:
- Soft female storyteller voice: `hi-IN-SwaraNeural` (rate="-10%", pitch="-2Hz").
  Explicitly forbids `hi-IN-MadhurNeural`.
- Warmth & de-harshness narration chain:
    highpass=f=80,lowpass=f=6800,
    equalizer=f=220:t=q:w=1.2:g=1.5,
    equalizer=f=3500:t=q:w=1.5:g=-2.0
  plus a very subtle warm room tail.
- Soft tanpura / flute pad & gentle chimes kept -20 dB below narration.
- True-peak limiter `alimiter=limit=0.89` (<= -1.5 dBTP) and two-pass
  FFmpeg loudnorm to **-16 LUFS**.

CLI usage:
    python3 audio_pipeline.py master <narration.wav> <music_bed.wav> <out.wav>
"""

import asyncio
import json
import os
import re
import subprocess
import sys

VOICE_NAME = "hi-IN-SwaraNeural"
VOICE_RATE = "-10%"
VOICE_PITCH = "-2Hz"
FORBIDDEN_VOICES = {"hi-IN-MadhurNeural"}

NARRATION_EQ_FILTER = (
    "highpass=f=80,"
    "lowpass=f=6800,"
    "equalizer=f=220:t=q:w=1.2:g=1.5,"
    "equalizer=f=3500:t=q:w=1.5:g=-2.0,"
    "aecho=0.8:0.88:28|44:0.08|0.05"
)

MUSIC_BELOW_VOICE_DB = -20.0
LIMITER_FILTER = "alimiter=limit=0.89:level=false"
TARGET_LUFS = -16.0
TARGET_TP = -1.5
SAMPLE_RATE = 48000


def validate_voice(voice: str) -> str:
    if voice in FORBIDDEN_VOICES or voice != VOICE_NAME:
        raise ValueError(
            f"Voice '{voice}' is forbidden by GeetaTalks Autopilot rules. "
            f"Always use '{VOICE_NAME}' (rate={VOICE_RATE}, pitch={VOICE_PITCH})."
        )
    return voice


async def _synth_async(text: str, mp3_path: str, voice: str, rate: str, pitch: str) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await comm.save(mp3_path)


def synthesize_narration_line(
    text: str,
    out_wav: str,
    voice: str = VOICE_NAME,
    rate: str = VOICE_RATE,
    pitch: str = VOICE_PITCH,
) -> str:
    """Synthesize a single line via hi-IN-SwaraNeural and apply warm EQ + room tail."""
    validate_voice(voice)
    mp3_path = os.path.splitext(out_wav)[0] + ".raw.mp3"
    asyncio.run(_synth_async(text, mp3_path, voice, rate, pitch))
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", mp3_path,
            "-af", NARRATION_EQ_FILTER,
            "-ar", str(SAMPLE_RATE),
            "-ac", "2",
            "-c:a", "pcm_s16le",
            "-loglevel", "error",
            out_wav,
        ],
        check=True,
    )
    if os.path.exists(mp3_path):
        os.remove(mp3_path)
    return out_wav


def _measure_rms_db(wav_path: str) -> float:
    proc = subprocess.run(
        [
            "ffmpeg", "-i", wav_path,
            "-af", "astats=metadata=1:reset=0",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    matches = re.findall(r"RMS level dB:\s*(-?\d+(?:\.\d+)?|-inf)", proc.stderr)
    if not matches or matches[-1] == "-inf":
        return -60.0
    return float(matches[-1])


def master_mix(narration_wav: str, music_bed_wav: str, out_wav: str, apply_eq: bool = True) -> dict:
    """Mix narration + music bed (-20 dB below voice), limit at 0.89, loudnorm to -16 LUFS."""
    voice_rms = _measure_rms_db(narration_wav)
    bed_rms = _measure_rms_db(music_bed_wav)
    target_bed_rms = voice_rms + MUSIC_BELOW_VOICE_DB
    bed_gain_db = target_bed_rms - bed_rms

    pre_wav = os.path.splitext(out_wav)[0] + ".pre_norm.wav"
    voice_chain = f"[0:a]{NARRATION_EQ_FILTER}[v];" if apply_eq else "[0:a]anull[v];"
    filter_complex = (
        f"{voice_chain}"
        f"[1:a]volume={bed_gain_db:.2f}dB[m];"
        f"[v][m]amix=inputs=2:duration=longest:dropout_transition=2:normalize=0,{LIMITER_FILTER}[mix]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", narration_wav,
            "-i", music_bed_wav,
            "-filter_complex", filter_complex,
            "-map", "[mix]",
            "-ar", str(SAMPLE_RATE),
            "-ac", "2",
            "-c:a", "pcm_s16le",
            "-loglevel", "error",
            pre_wav,
        ],
        check=True,
    )

    # Two-pass loudnorm to -16 LUFS, true peak <= -1.5 dBTP
    p1 = subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", pre_wav,
            "-af", f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r'\{[\s\S]*?"input_i"[\s\S]*?\}', p1.stderr)
    if not m:
        raise RuntimeError("Failed to parse loudnorm pass-1 JSON stats.")
    stats = json.loads(m.group(0))

    p2_filter = (
        f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=json,"
        f"{LIMITER_FILTER}"
    )
    p2 = subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", pre_wav,
            "-af", p2_filter,
            "-ar", str(SAMPLE_RATE),
            "-ac", "2",
            "-c:a", "pcm_s16le",
            out_wav,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    if os.path.exists(pre_wav):
        os.remove(pre_wav)

    m2 = re.search(r'\{[\s\S]*?"output_i"[\s\S]*?\}', p2.stderr)
    out_stats = json.loads(m2.group(0)) if m2 else {}
    return {
        "voice_rms_db": round(voice_rms, 2),
        "bed_gain_db": round(bed_gain_db, 2),
        "target_lufs": TARGET_LUFS,
        "output_i": out_stats.get("output_i"),
        "output_tp": out_stats.get("output_tp"),
    }


def main() -> None:
    args = sys.argv[1:]
    skip_eq = "--skip-eq" in args
    args = [a for a in args if a != "--skip-eq"]
    if len(args) == 4 and args[0] == "master":
        result = master_mix(args[1], args[2], args[3], apply_eq=not skip_eq)
        print(json.dumps(result, indent=2))
        return
    print(
        "Usage: python3 audio_pipeline.py master <narration.wav> <music_bed.wav> <out.wav> [--skip-eq]",
        file=sys.stderr,
    )
    sys.exit(2)


if __name__ == "__main__":
    main()
