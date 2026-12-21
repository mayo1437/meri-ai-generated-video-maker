#!/usr/bin/env python3
"""GeetaTalks v3 audio synthesis, mastering & natural-duration helper.

Enforces the permanent GeetaTalks v3 rules:
- Deep, soothing, weighty wise-elder voice: `hi-IN-MadhurNeural`
  (`pitch="-8Hz"`, `rate="+2%"`). Replaces and forbids `hi-IN-SwaraNeural`.
- Broadcast-clean narration chain (warm chest weight + clarity + subtle room tail):
    highpass=f=70,lowpass=f=8500,
    equalizer=f=150:t=q:w=1.0:g=2.5,
    equalizer=f=2800:t=q:w=1.2:g=1.5,
    equalizer=f=4500:t=q:w=1.8:g=-2.5,
    acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180
  plus a very subtle warm room tail (`aecho`).
- Deep tanpura / soft flute pad kept `-22 dB` below narration.
- True-peak limiter `alimiter=limit=0.84:level=false` (true peak <= -1.5 dBTP)
  and two-pass FFmpeg loudnorm to **-15.5 LUFS**.
- Natural voice-driven duration (typical 28–55s, strictly <= 59.5s — NEVER pad
  dead air or stretch speech to hit 60s), with 5 proportional visual beats
  (`0%–18%`, `18%–38%`, `38%–62%`, `62%–82%`, `82%–100%`) + ~1.5s gentle tail.
- Output frame rate constant: `TARGET_FPS = 35`.

CLI usage:
    python3 audio_pipeline.py master <narration.wav> <music_bed.wav> <out.wav> [--skip-eq]
    python3 audio_pipeline.py beats <audio_duration_s> [--tail 1.5]
"""

import asyncio
import json
import os
import re
import subprocess
import sys

VOICE_NAME = "hi-IN-MadhurNeural"
VOICE_RATE = "+2%"
VOICE_PITCH = "-8Hz"
FORBIDDEN_VOICES = {"hi-IN-SwaraNeural"}

NARRATION_EQ_FILTER = (
    "highpass=f=70,"
    "lowpass=f=8500,"
    "equalizer=f=150:t=q:w=1.0:g=2.5,"
    "equalizer=f=2800:t=q:w=1.2:g=1.5,"
    "equalizer=f=4500:t=q:w=1.8:g=-2.5,"
    "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,"
    "aecho=0.8:0.88:28|44:0.06|0.04"
)

MUSIC_BELOW_VOICE_DB = -22.0
LIMITER_FILTER = "alimiter=limit=0.84:level=false"
TARGET_LUFS = -15.5
TARGET_TP = -1.5
SAMPLE_RATE = 48000

# Video timing & natural duration rules (v3)
TARGET_FPS = 35
TYPICAL_MIN_DURATION_S = 28.0
TYPICAL_MAX_DURATION_S = 55.0
MAX_DURATION_S = 59.5
ENDING_TAIL_S = 1.5

BEAT_PROPORTIONS = (
    ("hook_struggle", 0.00, 0.18),
    ("setting_tension", 0.18, 0.38),
    ("divine_presence", 0.38, 0.62),
    ("shloka_awakening", 0.62, 0.82),
    ("payoff_stillness", 0.82, 1.00),
)


def validate_voice(voice: str) -> str:
    if voice in FORBIDDEN_VOICES or voice != VOICE_NAME:
        raise ValueError(
            f"Voice '{voice}' is forbidden by GeetaTalks v3 rules. "
            f"Always use '{VOICE_NAME}' (pitch={VOICE_PITCH}, rate={VOICE_RATE})."
        )
    return voice


def validate_duration(duration_s: float) -> float:
    """Enforce natural duration strictly <= 59.5s (never exceed 60s)."""
    dur = float(duration_s)
    if dur <= 0:
        raise ValueError(f"Duration must be positive, got {dur:.2f}s.")
    if dur > MAX_DURATION_S:
        raise ValueError(
            f"Duration {dur:.2f}s exceeds GeetaTalks v3 hard limit of {MAX_DURATION_S:.1f}s. "
            "Tighten the script naturally — never exceed 60s."
        )
    return dur


def compute_beat_windows(audio_duration_s: float, tail_s: float = ENDING_TAIL_S) -> dict:
    """Map the 5 visual story beats proportionally to actual narration duration + gentle tail."""
    audio_dur = validate_duration(audio_duration_s)
    tail = max(0.0, float(tail_s))
    total_dur = audio_dur + tail
    if total_dur > MAX_DURATION_S:
        raise ValueError(
            f"Total duration {total_dur:.2f}s (audio {audio_dur:.2f}s + tail {tail:.2f}s) "
            f"exceeds GeetaTalks v3 hard limit of {MAX_DURATION_S:.1f}s."
        )
    beats = []
    for name, p0, p1 in BEAT_PROPORTIONS:
        start = round(audio_dur * p0, 3)
        end = round(audio_dur * p1, 3)
        beats.append(
            {
                "beat": name,
                "start_s": start,
                "end_s": end,
                "duration_s": round(end - start, 3),
                "pct_range": f"{int(p0 * 100)}%–{int(p1 * 100)}%",
            }
        )
    return {
        "audio_duration_s": round(audio_dur, 3),
        "ending_tail_s": round(tail, 3),
        "total_duration_s": round(total_dur, 3),
        "fps": TARGET_FPS,
        "total_frames": int(round(total_dur * TARGET_FPS)),
        "within_typical_range": TYPICAL_MIN_DURATION_S <= audio_dur <= TYPICAL_MAX_DURATION_S,
        "beats": beats,
    }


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
    """Synthesize a single line via hi-IN-MadhurNeural and apply v3 broadcast EQ + room tail."""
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
    """Mix narration + music bed (-22 dB below voice), limit at 0.84, loudnorm to -15.5 LUFS."""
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

    # Two-pass loudnorm to -15.5 LUFS, true peak <= -1.5 dBTP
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
        "voice": VOICE_NAME,
        "pitch": VOICE_PITCH,
        "rate": VOICE_RATE,
        "voice_rms_db": round(voice_rms, 2),
        "bed_gain_db": round(bed_gain_db, 2),
        "target_lufs": TARGET_LUFS,
        "output_i": out_stats.get("output_i"),
        "output_tp": out_stats.get("output_tp"),
    }


def main() -> None:
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "beats":
        audio_dur = float(args[1])
        tail = ENDING_TAIL_S
        if "--tail" in args:
            t_idx = args.index("--tail")
            tail = float(args[t_idx + 1])
        print(json.dumps(compute_beat_windows(audio_dur, tail_s=tail), indent=2))
        return
    skip_eq = "--skip-eq" in args
    args = [a for a in args if a != "--skip-eq"]
    if len(args) == 4 and args[0] == "master":
        result = master_mix(args[1], args[2], args[3], apply_eq=not skip_eq)
        print(json.dumps(result, indent=2))
        return
    print(
        "Usage:\n"
        "  python3 audio_pipeline.py master <narration.wav> <music_bed.wav> <out.wav> [--skip-eq]\n"
        "  python3 audio_pipeline.py beats <audio_duration_s> [--tail 1.5]",
        file=sys.stderr,
    )
    sys.exit(2)


if __name__ == "__main__":
    main()
