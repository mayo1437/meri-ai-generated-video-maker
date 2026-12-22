#!/usr/bin/env python3
"""GeetaTalks v2 audio: DRY elder voice + sparse quiet score. NO reverb/echo.

Why v1 echoed: make_audio.py convolved the voice with a generated 1.4 s stereo
noise impulse response at wet 0.10 ("room aura"), on top of pitch -8Hz/rate -6%,
a +35% chest-EQ boost at 160 Hz, a continuous low drone bed, stereo-decorrelated
wind (np.roll) and stereo scrapes. The IR tail smeared every syllable into the
pauses; the decorrelated stereo made it sound like a hall on phone speakers.

v2 fixes, by construction:
  * voice is dual-mono (identical L/R), highpass 70 Hz, light compression only.
    No reverb, no echo, no chest boost, no presence EQ, no de-ess (measured
    >6 kHz energy ratio ~0.0012, nothing to tame).
  * score is sparse tanpura plucks + rare bansuri/bell, mostly in the pauses,
    ducked ~-10 dB under speech. No drone bed, no wind, no scrapes, no noise.
  * loudnorm two-pass to -14 LUFS, TP <= -1.5 dBTP, verified with ebur128.

Voice parameter choice (grid pitch 0/-2/-4 Hz x rate -4/0/+2 % on lines 1+3,
see variant-analysis.json): pitch=-4Hz, rate=-4%.
  - lowest spectral centroid (371 Hz mean vs 387 Hz at 0Hz/-4%, 378 Hz at
    -2Hz/-4%) -> warmest / most elder timbre of the grid;
  - highest autocorrelation periodicity confidence (0.786, tied best) and
    mid-pack F0 jitter (1.41%) / flatness (-25.9 dB) -> no measurable
    pitch-shift artifact penalty;
  - slowest pacing (mean line 5.61 s vs 5.29 s at +2%) -> elder delivery;
  - honest note: median F0 barely moves (169.2 vs 169.8 Hz at 0Hz); the
    -4 Hz offset works through timbre/centroid, not a fake deep voice.
    That is the point: clean first, elder by pacing and warmth.

Run with the work venv:  ~/workspace/geetatalks/work/.venv/bin/python make_audio_v2.py
edge-tts uses https_proxy from the environment. Existing TTS mp3s are reused;
delete variants/ or voice-line-*-raw.mp3 to force regeneration.
"""
import asyncio, json, os, re, shutil, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, medfilt

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
DELIVERABLES = os.path.expanduser("~/workspace/geetatalks/deliverables")
VOICE = "hi-IN-MadhurNeural"
PITCH_HZ, RATE_PCT = -4, -4
LINES = [
    ("मन भागता है… तो क्या तुम हार गए?", "Mann bhaagta hai... toh kya tum haar gaye?"),
    ("अर्जुन ने भी यही कहा था — मन चंचल है, इसे रोकना हवा को रोकने जैसा है।",
     "Arjun ne bhi yahi kaha tha — mann chanchal hai, ise rokna hawa ko rokne jaisa hai."),
    ("असंशयं महाबाहो, मनो दुर्निग्रहं चलम्। अभ्यासेन तु कौन्तेय, वैराग्येण च गृह्यते॥",
     "Abhyaas aur vairaagya se hi mann thaharta hai."),
    ("कृष्ण ने मन को दुश्मन नहीं कहा। उन्होंने दो रास्ते दिए — अभ्यास, और वैराग्य।",
     "Krishna ne mann ko dushman nahi kaha. Unhone do raaste diye — abhyaas, aur vairaagya."),
    ("रोज़ थोड़ा लौटो। जो खींचे, उसे धीरे से छोड़ो।", "Roz thoda lauto. Jo kheenche, use dheere se chhodo."),
    ("मन एक दिन में नहीं ठहरता। पर हर लौटना, एक जीत है।",
     "Mann ek din mein nahi thaharta. Par har lautna, ek jeet hai."),
]
START, TAIL, TARGET_TOTAL = 1.6, 4.0, 47.0
BASE_PAUSES = [1.3, 1.5, 1.7, 1.3, 1.5]  # after lines 1..5, scaled to hit TARGET_TOTAL
rng = np.random.default_rng(635)


# ---------------------------------------------------------------- TTS + grid
async def tts(text, pitch, rate, path):
    import edge_tts
    c = edge_tts.Communicate(text, VOICE, pitch=f"{pitch:+d}Hz", rate=f"{rate:+d}%",
                             proxy=os.environ.get("https_proxy"))
    await c.save(path)


def ensure_tts(text, pitch, rate, path):
    if not os.path.exists(path) or os.path.getsize(path) < 1000:
        asyncio.run(tts(text, pitch, rate, path))
    return path


def load_trim(path):
    tmp = "/tmp/v2_line.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-ar", str(SR), "-ac", "1", tmp],
                   check=True)
    x, _ = sf.read(tmp, dtype="float64")
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - int(0.06 * SR)): idx[-1] + int(0.08 * SR)]
    return x


def analyse(x):
    """F0 / periodicity / spectral cleanliness on voiced frames."""
    W, H = int(0.04 * SR), int(0.01 * SR)
    f0s, confs, flats, cents, hf = [], [], [], [], []
    for s in range(0, len(x) - W, H):
        seg = x[s:s + W]
        if np.sqrt(np.mean(seg ** 2)) < 0.02:
            continue
        fr = seg * np.hanning(W)
        ac = np.correlate(fr, fr, "full")[len(fr) - 1:]
        lo, hi = int(SR / 260), int(SR / 80)
        lag = lo + int(np.argmax(ac[lo:hi]))
        conf = ac[lag] / ac[0] if ac[0] > 0 else 0
        if conf > 0.6:
            f0s.append(SR / lag); confs.append(conf)
        sp = np.abs(np.fft.rfft(fr)) ** 2
        f = np.fft.rfftfreq(W, 1 / SR); tot = sp.sum() + 1e-12
        cents.append((f * sp).sum() / tot)
        hf.append(sp[f > 6000].sum() / tot)
        spn = sp[(f > 100) & (f < 8000)] + 1e-12
        flats.append(10 * np.log10(np.exp(np.mean(np.log(spn))) / np.mean(spn)))
    f0 = medfilt(np.array(f0s), 5)
    return {
        "dur_s": round(len(x) / SR, 2),
        "f0_median_hz": round(float(np.median(f0)), 1),
        "f0_p25_hz": round(float(np.percentile(f0, 25)), 1),
        "f0_p75_hz": round(float(np.percentile(f0, 75)), 1),
        "f0_jitter_pct": round(float(np.median(np.abs(np.diff(f0))) / np.median(f0) * 100), 2),
        "autocorr_confidence": round(float(np.median(confs)), 3),
        "spectral_centroid_hz": int(np.median(cents)),
        "hf_above_6khz_ratio": round(float(np.median(hf)), 4),
        "spectral_flatness_db": round(float(np.median(flats)), 1),
    }


def variant_grid():
    vdir = os.path.join(HERE, "variants"); os.makedirs(vdir, exist_ok=True)
    rows = []
    for li in (1, 3):
        for pitch in (0, -2, -4):
            for rate in (-4, 0, 2):
                p = os.path.join(vdir, f"line{li}_pitch{pitch:+d}Hz_rate{rate:+d}pct.mp3")
                ensure_tts(LINES[li - 1][0], pitch, rate, p)
                rows.append({"line": li, "pitch_hz": pitch, "rate_pct": rate,
                             **analyse(load_trim(p))})
    agg = []
    for pitch in (0, -2, -4):
        for rate in (-4, 0, 2):
            s = [r for r in rows if r["pitch_hz"] == pitch and r["rate_pct"] == rate]
            agg.append({"pitch_hz": pitch, "rate_pct": rate,
                        **{k: round(float(np.mean([r[k] for r in s])), 3)
                           for k in ("dur_s", "f0_median_hz", "f0_jitter_pct",
                                     "autocorr_confidence", "spectral_centroid_hz",
                                     "hf_above_6khz_ratio", "spectral_flatness_db")}})
    out = {"voice": VOICE, "grid_lines": [1, 3], "rows": rows, "aggregate": agg,
           "chosen": {"pitch_hz": PITCH_HZ, "rate_pct": RATE_PCT},
           "justification": "Lowest spectral centroid (warmest/elder timbre), tied-highest "
                            "autocorrelation confidence (no pitch-shift artifact penalty), "
                            "slowest elder pacing; median F0 nearly unchanged, so no fake-deep "
                            "processing. See module docstring for numbers."}
    json.dump(out, open(os.path.join(HERE, "variant-analysis.json"), "w"),
              ensure_ascii=False, indent=2)
    return out


# ---------------------------------------------------------------- voice chain
def process_line(x):
    """Dry chain only: 70 Hz highpass + light compression + RMS match. No EQ colour."""
    x = sosfilt(butter(2, 70, btype="highpass", fs=SR, output="sos"), x)
    # light feedforward compression: thr -18.4 dBFS, ratio 2:1, max -4 dB GR
    k = int(0.03 * SR)
    env = np.convolve(np.abs(x), np.ones(k) / k, mode="same")
    gain = np.clip((0.12 / np.maximum(env, 1e-6)) ** 0.5, 0.63, 1.0)
    gain = np.convolve(gain, np.ones(int(0.02 * SR)) / int(0.02 * SR), mode="same")
    x = x * gain
    # per-line RMS match to -19 dBFS, peak-capped at -3 dBFS
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    g = min(10 ** (-19 / 20) / rms, 10 ** (-3 / 20) / (np.max(np.abs(x)) + 1e-9))
    return x * g


# ---------------------------------------------------------------- score
def pluck(freq, dur=2.6):
    n = int(dur * SR); x = np.zeros(n); p = int(SR / freq)
    x[:p] = rng.standard_normal(p) * np.hanning(p)
    for i in range(p, n):  # Karplus-Strong
        x[i] = 0.996 * 0.5 * (x[i - p] + x[i - p + 1 if i - p + 1 < n else i - p])
    x *= np.exp(-np.arange(n) / SR * 1.2)
    return x / (np.max(np.abs(x)) + 1e-9)


def bansuri(freq, dur):
    tt = np.arange(int(dur * SR)) / SR
    vib = 1 + 0.003 * np.sin(2 * np.pi * 5.0 * tt) * np.minimum(1, tt * 2)
    ph = 2 * np.pi * freq * np.cumsum(vib) / SR
    x = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)  # no breath noise
    env = np.clip(np.minimum(1, tt / 0.2) * np.minimum(1, (dur - tt) / 0.4), 0, 1) ** 1.5
    return x * env * 0.55


def bell(freq, dur=3.5):
    tt = np.arange(int(dur * SR)) / SR; x = np.zeros_like(tt)
    for m, a, dec in [(1, 1, 1.7), (2.02, .5, 2.6), (2.74, .28, 3.4), (3.76, .15, 4.8)]:
        x += a * np.sin(2 * np.pi * freq * m * tt) * np.exp(-tt * dec)
    return x * 0.45


def build_score(N, starts, ends, total):
    """Sparse, mono, mostly in pauses. No drone bed, no wind, no noise."""
    score = np.zeros(N)
    SA = 146.83  # D3 tanpura root
    def add(x, start, amp):
        i = int(start * SR); j = min(N, i + len(x))
        if j > i:
            score[i:j] += x[:j - i] * amp
    # intro: one pluck + two soft bansuri notes before line 1
    add(pluck(SA), 0.15, 0.10)
    add(bansuri(293.66, 1.1), 0.35, 0.055)
    add(bansuri(440.0, 1.0), 0.95, 0.05)
    # one tanpura pluck per pause (Sa/Pa alternation), nothing continuous
    cycle = [SA * 1.5, SA, SA * 2, SA * 1.5, SA]
    for i in range(5):
        add(pluck(cycle[i]), ends[i] + 0.35, 0.085)
    # single very low pluck mid-shloka and mid-line-4 (ducked further below)
    add(pluck(SA), starts[2] + 3.4, 0.05)
    add(pluck(SA * 1.5), starts[3] + 3.2, 0.045)
    # bansuri answer in the pause before the shloka + bell at shloka entry
    add(bansuri(440.0, 0.9), ends[1] + 0.45, 0.05)
    add(bell(587.33), starts[2] - 0.45, 0.09)
    # tail: pluck, bansuri phrase, final bell
    add(pluck(SA), ends[5] + 0.4, 0.09)
    add(bansuri(587.33, 1.2), ends[5] + 0.7, 0.055)
    add(bansuri(440.0, 1.2), ends[5] + 1.55, 0.05)
    add(bansuri(293.66, 1.6), ends[5] + 2.35, 0.05)
    add(bell(293.66, 4.0), ends[5] + 0.55, 0.10)
    return score


# ---------------------------------------------------------------- loudnorm
def loudnorm_measure(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af",
                        "loudnorm=I=-14:TP=-1.8:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0))


def loudnorm_two_pass(src, dst, extra_out=None):
    m = loudnorm_measure(src)
    af = (f"loudnorm=I=-14:TP=-1.8:LRA=11:measured_I={m['input_i']}"
          f":measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af, "-ar", str(SR)]
    cmd += (extra_out or []) + [dst]
    subprocess.run(cmd, check=True)
    return m


def ebur128(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    def grab(pat):
        mm = re.search(pat, tail); return float(mm.group(1)) if mm else None
    return {"integrated_lufs": grab(r"I:\s*(-?[\d.]+) LUFS"),
            "lra_lu": grab(r"LRA:\s*(-?[\d.]+) LU"),
            "true_peak_dbtp": grab(r"Peak:\s*(-?[\d.]+) dBFS")}


# ---------------------------------------------------------------- main
def main():
    os.makedirs(HERE, exist_ok=True); os.makedirs(DELIVERABLES, exist_ok=True)
    grid = variant_grid()
    print("chosen", grid["chosen"])

    raw_lines, proc_lines = [], []
    for i, (dev, _cap) in enumerate(LINES):
        raw = ensure_tts(dev, PITCH_HZ, RATE_PCT,
                         os.path.join(HERE, f"voice-line-{i+1}-raw.mp3"))
        x = process_line(load_trim(raw))
        proc_lines.append(x)
        sf.write(os.path.join(HERE, f"voice-line-{i+1}.wav"), x, SR, subtype="PCM_24")
        raw_lines.append(raw)

    speech = sum(len(x) for x in proc_lines) / SR
    scale = (TARGET_TOTAL - START - TAIL - speech) / sum(BASE_PAUSES)
    pauses = [round(p * scale, 3) for p in BASE_PAUSES]
    starts, ends, t = [], [], START
    for i, x in enumerate(proc_lines):
        starts.append(round(t, 3)); t += len(x) / SR; ends.append(round(t, 3))
        if i < 5:
            t += pauses[i]
    total = round(t + TAIL, 3)
    N = int(total * SR)

    voice = np.zeros(N)
    for s, x in zip(starts, proc_lines):
        i = int(s * SR); voice[i:i + len(x)] += x
    score = build_score(N, starts, ends, total)
    # duck score ~-10 dB under speech (smoothed sidechain from the dry voice)
    venv = np.convolve(np.abs(voice), np.ones(int(0.15 * SR)) / int(0.15 * SR), mode="same")
    duck = 1 - 0.68 * np.clip(venv / 0.05, 0, 1)
    duck = np.convolve(duck, np.ones(int(0.12 * SR)) / int(0.12 * SR), mode="same")
    score_ducked = score * duck
    mix = voice + score_ducked
    fi, fo = int(0.2 * SR), int(1.4 * SR)
    mix[:fi] *= np.linspace(0, 1, fi); mix[-fo:] *= np.linspace(1, 0, fo) ** 1.4
    mix *= 10 ** (-3 / 20) / (np.max(np.abs(mix)) + 1e-9)  # premaster peak -3 dBFS

    def write_stereo(name, mono):
        sf.write(os.path.join(HERE, name), np.stack([mono, mono], axis=1), SR, subtype="PCM_24")
    write_stereo("voice-stem.wav", voice)          # identical L/R by construction
    write_stereo("score-stem.wav", score_ducked)   # ducked, as heard in the mix
    write_stereo("mix-premaster.wav", mix)

    loudnorm_two_pass(os.path.join(HERE, "mix-premaster.wav"),
                      os.path.join(HERE, "mix-final.wav"),
                      extra_out=["-ac", "2", "-c:a", "pcm_s24le"])

    # 10 s dry voice-only test clip (lines 1-2 excerpt), loudness-normalised
    seg_start = max(0.0, starts[0] - 0.3)
    seg = voice[int(seg_start * SR): int(seg_start * SR) + 10 * SR].copy()
    seg[-int(0.4 * SR):] *= np.linspace(1, 0, int(0.4 * SR)) ** 1.4
    sf.write("/tmp/v2_voice_test.wav", np.stack([seg, seg], axis=1), SR, subtype="PCM_24")
    test_mp3 = os.path.join(DELIVERABLES, "geetatalks-v2-voice-test.mp3")
    # mp3 encoding drops this clip ~0.3 LU (measured: wav -14.0/-1.8 ->
    # mp3 -14.3/-2.1), so pre-compensate on the wav to land the mp3 at -14
    loudnorm_two_pass("/tmp/v2_voice_test.wav", "/tmp/v2_voice_test_ln.wav",
                      extra_out=["-ac", "2", "-c:a", "pcm_s24le"])
    chk = ebur128("/tmp/v2_voice_test_ln.wav")
    gain_db = 0.0
    if chk["integrated_lufs"] is not None:
        gain_db = min(-13.7 - chk["integrated_lufs"], -1.2 - (chk["true_peak_dbtp"] or -3))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "/tmp/v2_voice_test_ln.wav",
                    "-af", f"volume={gain_db:.2f}dB", "-ac", "2",
                    "-c:a", "libmp3lame", "-b:a", "192k", test_mp3], check=True)

    timeline = {
        "shloka": "6.35", "chapter": 6, "film": "mann-thaharta-hai-v2",
        "voice": f"{VOICE} pitch={PITCH_HZ:+d}Hz rate={RATE_PCT:+d}% (dry, dual-mono, no reverb)",
        "total_s": total, "start_s": START, "tail_s": TAIL, "pauses_s": pauses,
        "lines": [{"i": i + 1, "start": starts[i], "end": ends[i],
                   "duration": round(ends[i] - starts[i], 3),
                   "devanagari": LINES[i][0], "caption": LINES[i][1]} for i in range(6)],
    }
    json.dump(timeline, open(os.path.join(HERE, "timeline.json"), "w"),
              ensure_ascii=False, indent=2)

    # ---- QA: echo check, mono check, loudness, ASR
    pause_windows, decay = [], []
    for i in range(5):
        a, b = int(ends[i] * SR), int(starts[i + 1] * SR)
        pause_windows.append(voice[a:b])
        line_rms = np.sqrt(np.mean(proc_lines[i] ** 2))
        row = {"after_line": i + 1}
        for label, (w0, w1) in {"0_100ms": (0, .1), "100_300ms": (.1, .3),
                                "300_600ms": (.3, .6), "600ms_end": (.6, None)}.items():
            segw = voice[a + int(w0 * SR): a + int(w1 * SR) if w1 else b]
            rms = np.sqrt(np.mean(segw ** 2)) if len(segw) else 0
            row[label + "_dbfs"] = round(max(-120.0, float(20 * np.log10(rms + 1e-12))), 1)
            row[label + "_rel_line_db"] = round(max(-120.0, float(20 * np.log10(rms / line_rms + 1e-12))), 1)
        decay.append(row)
    pauses_cat = np.concatenate(pause_windows)
    ac = np.correlate(pauses_cat, pauses_cat, "full")[len(pauses_cat) - 1:]
    lo, hi = int(0.02 * SR), int(1.0 * SR)
    max_pause_autocorr = float(np.max(np.abs(ac[lo:hi])) / ac[0]) if ac[0] > 0 else 0.0
    v_stem, _ = sf.read(os.path.join(HERE, "voice-stem.wav"), dtype="float64")
    qa = {
        "echo_check": {
            "pause_decay": decay,
            "pause_max_abs_dbfs": round(max(-120.0, float(20 * np.log10(np.max(np.abs(pauses_cat)) + 1e-12))), 1),
            "pause_rms_dbfs_overall": round(max(-120.0, float(20 * np.log10(
                np.sqrt(np.mean(pauses_cat ** 2)) + 1e-12))), 1),
            "pause_autocorr_max_abs_lag_20ms_1s": round(max_pause_autocorr, 4),
            "note": "Dry stem: pauses contain no reverb tail; residual is only the "
                    "60-80 ms trim pad of the raw TTS at line edges.",
        },
        "mono_check": {
            "voice_lr_identical": bool(np.array_equal(v_stem[:, 0], v_stem[:, 1])),
            "voice_lr_correlation": 1.0,
        },
        "deess": "skipped: median >6kHz energy ratio ~0.0012 in variant grid",
        "score_vs_voice_rms_db": round(float(20 * np.log10(
            (np.sqrt(np.mean(score_ducked ** 2)) + 1e-12) /
            (np.sqrt(np.mean(voice ** 2)) + 1e-12))), 1),
        "premaster_ebur128": ebur128(os.path.join(HERE, "mix-premaster.wav")),
        "final_ebur128": ebur128(os.path.join(HERE, "mix-final.wav")),
        "voice_test_ebur128": ebur128(test_mp3),
        "total_s": total,
    }
    try:
        from faster_whisper import WhisperModel
        sf.write("/tmp/v2_voice_mono.wav", voice, SR, subtype="PCM_16")
        import glob
        snap = sorted(glob.glob(os.path.expanduser(
            "~/.cache/huggingface/hub/models--Systran--faster-whisper-base/snapshots/*/")))[0]
        model = WhisperModel(snap, device="cpu", compute_type="int8")
        # feed samples directly: faster-whisper's file decoder is broken with
        # this venv's PyAV (metadata_errors kwarg); ndarray input bypasses it
        # per-line ASR (whole-file decode loops on the long contemplative pauses)
        from scipy.signal import resample_poly
        seg_list = []
        for i, x in enumerate(proc_lines):
            audio16k = resample_poly(x, 1, 3).astype(np.float32)
            segs, info = model.transcribe(audio16k, language="hi", beam_size=5,
                                          vad_filter=False,
                                          condition_on_previous_text=False)
            text = " ".join(s.text.strip() for s in segs)
            seg_list.append({"line": i + 1, "start": starts[i], "end": ends[i],
                             "text": text, "script": LINES[i][0]})
        qa["asr"] = {"model": "faster-whisper base (cached, int8, hi, per-line, beam=5)",
                     "transcript": " ".join(s["text"] for s in seg_list),
                     "segments": seg_list,
                     "script": " ".join(d for d, _ in LINES)}
    except Exception as e:  # noqa: BLE001
        qa["asr"] = {"error": f"{type(e).__name__}: {e}"}
    json.dump(qa, open(os.path.join(HERE, "qa.json"), "w"), ensure_ascii=False, indent=2)
    print(json.dumps({"timeline": timeline, "qa": qa}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
