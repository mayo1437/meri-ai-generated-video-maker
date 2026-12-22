#!/usr/bin/env python3
"""GeetaTalks full film audio (~48-54 s), replicating the Suhani-approved
15 s audio-first mix (../audio-15s/make_audio_15s.py):
gentle-gravelly premium Hindi old-man voice, continuous narration NO pauses,
clean/dry no echo, situational tanpura/bansuri/bells/rain BGM arc
sidechain-ducked ~9 dB under voice, -14 LUFS.

Voice: /opt/hatch/bin/tts speak --voice 'avocado_v2:vd_c8_hi_in_49057d8b7764'
--language hi --speed 72 (speed 100 gave only ~37 s tightened voice for this
script, too short for the 48-52 s film; 72 = slower elder pace, same voice).
8 segments in voice-raw/seg1..8.mp3, generated separately for prosody.
Internal silences > 0.25 s tightened to 0.19 s; segments RMS-trimmed and joined with 0.18 s.
Voice chain dry only: 70 Hz highpass + light compression, dual-mono.

BGM arc: rain/wind tension (seg 1-2) -> Krishna light + bansuri/bell swell
(seg 3-4) -> footsteps plucks (5) -> knots softening (5-6) -> diya warmth
pad (6-7) -> sunrise resolve + invitation swell (8) -> 2 s BGM outro tail.
0.4 s BGM intro before voice. Continuous, ducked, correlated stereo.

Run: ~/workspace/geetatalks/work/.venv/bin/python make_audio_full.py
"""
import glob, json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
DELIVERABLES = os.path.expanduser("~/workspace/geetatalks/deliverables")
LEAD, OUTRO = 0.4, 2.0
SCRIPT = [
    "मन भागता है, तो क्या तुम हार गए?",
    "अर्जुन ने भी यही कहा था — मन चंचल है, इसे रोकना हवा को रोकने जैसा है।",
    "कृष्ण मुस्कुराए और बोले — असंशयं महाबाहो, मनो दुर्निग्रहं चलम्। अभ्यासेन तु कौन्तेय, वैराग्येण च गृह्यते॥",
    "मतलब साफ है — मन दुश्मन नहीं है।",
    "अभ्यास से बार-बार लौटो, वैराग्य से धीरे-धीरे छोड़ो।",
    "जब ध्यान भटके, खुद को कोसो मत। साँस पर लौटो, नाम पर लौटो।",
    "हर लौटना मन को सिखाता है कि घर कहाँ है।",
    "और तुम? तुम्हारा मन सबसे ज़्यादा कब भागता है? कमेंट में बताओ।",
]
CAPTIONS = [
    "Mann bhaagta hai, toh kya tum haar gaye?",
    "Arjun ne bhi yahi kaha tha — mann chanchal hai, ise rokna hawa ko rokne jaisa hai.",
    "Krishna muskuraye aur bole —",
    "Matlab saaf hai — mann dushman nahi hai.",
    "Abhyaas se baar-baar lauto, vairaagya se dheere-dheere chhodo.",
    "Jab dhyaan bhatke, khud ko koso mat. Saans par lauto, naam par lauto.",
    "Har lautna mann ko sikhata hai ki ghar kahan hai.",
    "Aur tum? Tumhara mann sabse zyada kab bhaagta hai? Comment mein batao.",
]
rng = np.random.default_rng(635)


def silence_runs(x, thr_db=-35.0):
    w = int(0.01 * SR); n = len(x) // w
    rms = np.sqrt(np.mean(x[:n * w].reshape(n, w) ** 2, axis=1))
    quiet = rms < 10 ** (thr_db / 20)
    runs, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            runs.append((i * 0.01, j * 0.01)); i = j
        else:
            i += 1
    return runs


def max_gap(x, thr_db=-35.0):
    runs = [b - a for a, b in silence_runs(x, thr_db)]
    return round(max(runs), 2) if runs else 0.0


def tighten(x, max_gap_s=0.25, keep_s=0.19):
    cuts = [(a + keep_s, b) for a, b in silence_runs(x)
            if a > 0.05 and b < len(x) / SR - 0.05 and (b - a) > max_gap_s]
    if not cuts:
        return x, []
    out, prev = [], 0
    for a, b in cuts:
        out.append(x[prev:int(a * SR)]); prev = int(b * SR)
    out.append(x[prev:])
    y, fade = out[0], int(0.01 * SR)
    for seg in out[1:]:
        ramp = np.linspace(0, 1, fade)
        y = np.concatenate([y[:-fade],
                            y[-fade:] * (1 - ramp) + seg[:fade] * ramp, seg[fade:]])
    return y, [(round(a, 2), round(b, 2)) for a, b in cuts]


def load_segment(i):
    mp3 = os.path.join(HERE, "voice-raw", f"seg{i}.mp3")
    if not os.path.exists(mp3):
        subprocess.run(["/opt/hatch/bin/tts", "speak", "--voice",
                        "avocado_v2:vd_c8_hi_in_49057d8b7764", "--language", "hi",
                        "--speed", "72", "--text", SCRIPT[i - 1],
                        "--output", mp3], check=True)
    wav = f"/tmp/full_seg{i}.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-ar", str(SR),
                    "-ac", "1", wav], check=True)
    x, _ = sf.read(wav, dtype="float64")
    # trim head/tail decay below -35 dB RMS so joins have no hidden gap
    w = int(0.01 * SR); n = len(x) // w
    rms = np.sqrt(np.mean(x[:n * w].reshape(n, w) ** 2, axis=1))
    loud = np.where(rms >= 10 ** (-35 / 20))[0]
    x = x[max(0, loud[0] * w - int(0.02 * SR)):(loud[-1] + 1) * w + int(0.03 * SR)]
    return tighten(x)


def process_voice(x):
    x = sosfilt(butter(2, 70, btype="highpass", fs=SR, output="sos"), x)
    k = int(0.03 * SR)
    env = np.convolve(np.abs(x), np.ones(k) / k, mode="same")
    gain = np.clip((0.12 / np.maximum(env, 1e-6)) ** 0.5, 0.63, 1.0)
    gain = np.convolve(gain, np.ones(int(0.02 * SR)) / int(0.02 * SR), mode="same")
    x = x * gain
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    g = min(10 ** (-18.5 / 20) / rms, 10 ** (-3 / 20) / (np.max(np.abs(x)) + 1e-9))
    return x * g


# ---------------------------------------------------------------- BGM
def pluck(freq, dur=2.8, decay=1.1):
    n = int(dur * SR); x = np.zeros(n); p = int(SR / freq)
    x[:p] = rng.standard_normal(p) * np.hanning(p)
    for i in range(p, n):
        x[i] = 0.996 * 0.5 * (x[i - p] + x[i - p + 1 if i - p + 1 < n else i - p])
    x *= np.exp(-np.arange(n) / SR * decay)
    return x / (np.max(np.abs(x)) + 1e-9)


def bansuri(freq, dur, attack=0.35):
    tt = np.arange(int(dur * SR)) / SR
    vib = 1 + 0.0035 * np.sin(2 * np.pi * 5.0 * tt) * np.minimum(1, tt * 1.5)
    ph = 2 * np.pi * freq * np.cumsum(vib) / SR
    x = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    env = np.clip(np.minimum(1, tt / attack) * np.minimum(1, (dur - tt) / 0.5),
                  0, 1) ** 1.3
    return x * env * 0.55


def bell(freq, dur=3.5):
    tt = np.arange(int(dur * SR)) / SR; x = np.zeros_like(tt)
    for m, a, dec in [(1, 1, 1.6), (2.02, .5, 2.5), (2.74, .28, 3.3), (3.76, .14, 4.6)]:
        x += a * np.sin(2 * np.pi * freq * m * tt) * np.exp(-tt * dec)
    return x * 0.45


def pad(freqs, dur):
    tt = np.arange(int(dur * SR)) / SR; x = np.zeros_like(tt)
    for f in freqs:
        x += np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2 * tt)
    env = (np.clip(tt / 1.8, 0, 1) * np.clip((dur - tt) / 1.8, 0, 1)) ** 1.2
    env *= 0.9 + 0.1 * np.sin(2 * np.pi * 0.22 * tt)  # diya flicker
    return x * env / len(freqs)


def build_bgm(N, total, seg, voice_end):
    """seg = list of segment start times (8). Scene-arc stereo BGM."""
    bgm = np.zeros((N, 2)); SA = 146.83  # D
    s3, s4, s5, s6, s7, s8 = seg[2], seg[3], seg[4], seg[5], seg[6], seg[7]
    def add(x, start, amp, pan=0.0):
        i = int(start * SR); j = min(N, i + len(x))
        if j > i and start >= 0:
            bgm[i:j, 0] += x[:j - i] * amp * np.sqrt(1 - pan)
            bgm[i:j, 1] += x[:j - i] * amp * np.sqrt(1 + pan)
    tt = np.arange(N) / SR
    # rain/wind tension seg 1-2, dies as Krishna enters (seg 3)
    noise = rng.standard_normal(N)
    wind = sosfilt(butter(2, [250, 1100], btype="band", fs=SR, output="sos"), noise)
    wind /= np.max(np.abs(wind))
    rain = sosfilt(butter(2, [1800, 6500], btype="band", fs=SR, output="sos"),
                   rng.standard_normal(N))
    rain /= np.max(np.abs(rain))
    wind_env = (np.clip(tt / 0.6, 0, 1) *
                np.clip((s3 + 1.6 - tt) / 2.2, 0, 1) ** 1.5)
    wind_env *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.13 * tt + 1.0)
    bgm[:, 0] += wind * wind_env * 0.030 + rain * wind_env * 0.010
    bgm[:, 1] += wind * wind_env * 0.026 + rain * wind_env * 0.009
    # tanpura throughout: minor (komal Ga) in tension, warm Sa/Pa/Sa' after
    t, ci = 0.05, 0
    while t < total - 0.3:
        if t < s3:
            freq, amp = [SA, SA * 1.5, SA * 1.189, SA * 1.5][ci % 4], 0.075
        else:
            freq, amp = [SA, SA * 1.5, SA * 2, SA * 1.5][ci % 4], 0.085
        add(pluck(freq), t, amp, pan=-0.18 if ci % 2 else 0.18)
        t += 1.6; ci += 1
    # sparse tense plucks seg 1-2
    add(pluck(SA * 2 * 1.189, 2.2), seg[0] + 1.7, 0.045, pan=0.15)
    add(pluck(SA * 2, 2.2), seg[1] + 2.2, 0.04, pan=-0.15)
    add(pluck(SA * 2 * 1.189, 2.2), seg[1] + 4.6, 0.04, pan=0.15)
    # Krishna light seg 3: bell + bansuri swell; seg 4 warm answer
    add(bell(587.33), s3 - 0.15, 0.11)
    for st, f, d in [(s3 + 0.1, 440.0, 1.8), (s3 + 1.6, 554.37, 1.8),
                     (s3 + 3.2, 587.33, 2.2), (s3 + 5.4, 493.88, 2.0),
                     (s3 + 7.4, 440.0, 2.2)]:
        add(bansuri(f, d), st, 0.060, pan=0.1)
    add(bell(440.0), s4 + 0.1, 0.07)
    add(bansuri(587.33, 2.0), s4 + 0.8, 0.052, pan=-0.08)
    # footsteps plucks seg 5 (returning steps), knots softening seg 5-6
    step_notes = [SA * 2, SA * 3, SA * 4, SA * 3]
    t, k = s5 + 0.2, 0
    while t < s6 - 0.2:
        add(pluck(step_notes[k % 4], 1.3, decay=1.8), t, 0.034,
            pan=-0.25 if k % 2 else 0.25)
        t += 0.58; k += 1
    for st, f in [(s5 + 1.2, 587.33), (s5 + 3.0, 554.37), (s6 + 0.6, 493.88),
                  (s6 + 2.6, 440.0)]:
        add(bansuri(f, 1.9), st, 0.048, pan=0.06)
    add(bell(493.88), s6 + 0.1, 0.055)
    # diya warmth pad seg 6-7, gentle bansuri seg 7
    add(pad([SA, SA * 1.5, SA * 2], (s8 - s6) + 1.5), s6 - 0.3, 0.045)
    add(bansuri(440.0, 2.2), s7 + 0.3, 0.055, pan=-0.08)
    add(bansuri(554.37, 2.0), s7 + 2.3, 0.052, pan=0.08)
    add(bell(440.0), s7 + 0.1, 0.06)
    # sunrise resolve + invitation swell seg 8, outro tail
    add(bell(587.33), s8 - 0.1, 0.085)
    for st, f, d in [(s8 + 0.3, 440.0, 1.9), (s8 + 2.0, 554.37, 1.9),
                     (s8 + 3.7, 587.33, 2.1), (voice_end - 0.3, 493.88, 1.8),
                     (voice_end + 0.85, 440.0, 1.9)]:
        add(bansuri(f, d), st, 0.064, pan=-0.06)
    add(bell(293.66, 4.0), total - 2.6, 0.10)
    add(pluck(SA, 3.2, decay=0.9), total - 2.4, 0.09)
    swell = (0.82 + 0.35 * np.exp(-((tt - (s3 + 2.2)) / 3.0) ** 2)
             + 0.25 * np.exp(-((tt - (s7 + 1.5)) / 2.6) ** 2)
             + 0.42 * np.exp(-((tt - (total - 2.8)) / 2.4) ** 2))
    bgm *= swell[:, None]
    return bgm


# ---------------------------------------------------------------- loudnorm
def loudnorm_measure(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af",
                        "loudnorm=I=-14:TP=-1.8:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    return json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))


def loudnorm_two_pass(src, dst, extra_out=None):
    m = loudnorm_measure(src)
    af = (f"loudnorm=I=-14:TP=-1.8:LRA=11:measured_I={m['input_i']}"
          f":measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af,
                    "-ar", str(SR)] + (extra_out or []) + [dst], check=True)


def ebur128(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    def grab(pat):
        mm = re.search(pat, tail)
        return float(mm.group(1)) if mm else None
    return {"integrated_lufs": grab(r"I:\s*(-?[\d.]+) LUFS"),
            "lra_lu": grab(r"LRA:\s*(-?[\d.]+) LU"),
            "true_peak_dbtp": grab(r"Peak:\s*(-?[\d.]+) dBFS")}


def silencedetect(path, thr="-35dB", d=0.1):
    r = subprocess.run(["ffmpeg", "-i", path, "-af",
                        f"silencedetect=noise={thr}:d={d}", "-f", "null", "-"],
                       capture_output=True, text=True)
    durs = [float(v) for v in re.findall(r"silence_duration: ([\d.]+)", r.stderr)]
    return {"max_silence_s": round(max(durs), 2) if durs else 0.0,
            "silences_over_0.4s": [round(v, 2) for v in durs if v > 0.4]}


def main():
    os.makedirs(HERE, exist_ok=True); os.makedirs(DELIVERABLES, exist_ok=True)
    segs, all_cuts = [], []
    for i in range(1, 9):
        x, cuts = load_segment(i)
        segs.append(x); all_cuts.append(cuts)
        print(f"seg{i}: {len(x)/SR:.2f}s cuts={cuts}")
    gap = np.zeros(int(0.18 * SR))
    voice_line = segs[0]
    starts_rel = [0.0]
    for x in segs[1:]:
        starts_rel.append((len(voice_line) + len(gap)) / SR)
        voice_line = np.concatenate([voice_line, gap, x])
    voice_line = process_voice(voice_line)
    voice_end = LEAD + len(voice_line) / SR
    total = round(voice_end + OUTRO, 2)
    seg_starts = [round(LEAD + t, 2) for t in starts_rel]
    seg_ends = [round(seg_starts[i] + len(segs[i]) / SR, 2) for i in range(8)]
    N = int(total * SR)
    voice = np.zeros(N)
    voice[int(LEAD * SR):int(LEAD * SR) + len(voice_line)] += voice_line

    bgm = build_bgm(N, total, seg_starts, voice_end) * 1.5  # match approved 15s BGM/voice RMS
    venv = np.convolve(np.abs(voice), np.ones(int(0.15 * SR)) / int(0.15 * SR),
                       mode="same")
    duck = 1 - 0.65 * np.clip(venv / 0.04, 0, 1)
    duck = np.convolve(duck, np.ones(int(0.14 * SR)) / int(0.14 * SR), mode="same")
    bgm_ducked = bgm * duck[:, None]
    mix = np.stack([voice, voice], axis=1) + bgm_ducked
    fi, fo = int(0.06 * SR), int(0.75 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix[-fo:] *= (np.linspace(1, 0, fo) ** 1.4)[:, None]
    mix *= 10 ** (-3 / 20) / (np.max(np.abs(mix)) + 1e-9)

    sf.write(os.path.join(HERE, "voice-stem-full.wav"),
             np.stack([voice, voice], axis=1), SR, subtype="PCM_24")
    sf.write(os.path.join(HERE, "score-stem-full.wav"), bgm_ducked, SR, subtype="PCM_24")
    sf.write(os.path.join(HERE, "mix-premaster-full.wav"), mix, SR, subtype="PCM_24")
    final_wav = os.path.join(HERE, "mix-final-full.wav")
    loudnorm_two_pass(os.path.join(HERE, "mix-premaster-full.wav"), final_wav,
                      extra_out=["-ac", "2", "-c:a", "pcm_s24le"])
    # deliverable mp3 from final wav; nudge gain if encode shifts loudness
    mp3 = os.path.join(DELIVERABLES, "geetatalks-full-audio.mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", final_wav, "-ac", "2",
                    "-c:a", "libmp3lame", "-b:a", "192k", mp3], check=True)
    m = ebur128(mp3)
    if m["integrated_lufs"] is not None and abs(m["integrated_lufs"] + 14) > 0.3:
        gain = min(-14.0 - m["integrated_lufs"], -1.6 - (m["true_peak_dbtp"] or -3))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", final_wav, "-af",
                        f"volume={gain:.2f}dB", "-ac", "2", "-c:a", "libmp3lame",
                        "-b:a", "192k", mp3], check=True)

    final, _ = sf.read(final_wav, dtype="float64")
    corr = float(np.corrcoef(final[:, 0], final[:, 1])[0, 1])
    qa = {
        "film": "mann-thaharta-hai-v2 full",
        "voice": "Muse premium TTS avocado_v2:vd_c8_hi_in_49057d8b7764 "
                 "(gentle gravelly old-man), --language hi --speed 72, dry, "
                 "dual-mono, no reverb/echo",
        "speed_note": "speed 100 tightened voice was ~37 s (film would be ~39 s); "
                      "72 gives the 48-54 s target at a slower elder pace",
        "total_s": total, "voice_start_s": LEAD, "voice_end_s": round(voice_end, 2),
        "bgm_intro_s": LEAD, "bgm_outro_tail_s": OUTRO,
        "segments": [{"id": i + 1, "start": seg_starts[i], "end": seg_ends[i],
                      "caption": CAPTIONS[i], "script_devanagari": SCRIPT[i]}
                     for i in range(8)],
        "silence_cuts_applied_per_segment": all_cuts,
        "max_internal_silence_voice_stem_35db_s": max_gap(
            voice[int(LEAD * SR):int(voice_end * SR)]),
        "max_silence_gap_final_mix_35db_s": max_gap(final[:, 0]),
        "ffmpeg_silencedetect_final_35db": silencedetect(final_wav),
        "ffmpeg_silencedetect_mp3_35db": silencedetect(mp3),
        "stereo_correlation_final": round(corr, 3),
        "bgm_vs_voice_rms_db": round(float(20 * np.log10((np.sqrt(np.mean(bgm_ducked ** 2)) + 1e-12) / (np.sqrt(np.mean(voice ** 2)) + 1e-12))), 1),
        "duck_db_under_voice_approx": round(float(-20 * np.log10(0.35)), 1),
        "final_ebur128": ebur128(final_wav),
        "mp3_ebur128": ebur128(mp3),
        "bgm_arc": "rain/wind tension seg1-2; Krishna bell+bansuri swell seg3-4; "
                   "footsteps plucks seg5; knots-softening bansuri seg5-6; "
                   "diya warmth pad seg6-7; sunrise resolve + invitation swell seg8",
    }
    try:
        from faster_whisper import WhisperModel
        snap = sorted(glob.glob(os.path.expanduser(
            "~/.cache/huggingface/hub/models--Systran--faster-whisper-base/snapshots/*/")))[0]
        model = WhisperModel(snap, device="cpu", compute_type="int8")
        segs_asr, _ = model.transcribe(
            resample_poly(voice_line, 1, 3).astype(np.float32), language="hi",
            beam_size=5, vad_filter=False, condition_on_previous_text=False)
        qa["asr"] = {"model": "faster-whisper base (cached, int8, hi, beam=5)",
                     "transcript": " ".join(s.text.strip() for s in segs_asr)}
    except Exception as e:  # noqa: BLE001
        qa["asr"] = {"error": f"{type(e).__name__}: {e}"}
    json.dump(qa, open(os.path.join(HERE, "timeline-full.json"), "w"),
              ensure_ascii=False, indent=2)
    print(json.dumps(qa, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
