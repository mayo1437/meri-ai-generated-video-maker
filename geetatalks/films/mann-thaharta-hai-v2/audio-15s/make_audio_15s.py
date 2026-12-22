#!/usr/bin/env python3
"""GeetaTalks v2 15 s cut: premium old-man voice, NO pauses, scene-arc BGM.

Voice: Muse premium TTS "gentle gravelly" male (avocado_v2:vd_c8_hi_in_49057d8b7764),
file ~/workspace/geetatalks/deliverables/voice-test-gentle-gravelly.mp3
(regenerate if missing: /opt/hatch/bin/tts speak --voice
'avocado_v2:vd_c8_hi_in_49057d8b7764' --language hi).
Script: "मन भागता है, तो क्या तुम हार गए? अर्जुन ने भी यही कहा था। कृष्ण बोले,
अभ्यास और वैराग्य से ही मन ठहरता है। रोज़ लौटो, और धीरे-धीरे छोड़ो।"

Suhani: no pauses, clean soothing old-man voice front, great BGM per scene.
  * every internal silence > 0.30 s is tightened to 0.22 s (10 ms crossfades,
    no clicks) -- raw gaps were 0.63/0.68/0.33/0.63 s at -35 dB;
  * voice chain is dry only: 70 Hz highpass + light compression, dual-mono,
    NO reverb/echo/EQ colour;
  * BGM composed to the arc, continuous 0-15 s, ducked ~9 dB under speech:
      0-4.7 s   rain/wind tension: low tanpura, soft wind, sparse minor plucks
      ~4.9 s    Krishna enters: bell + bansuri phrase, warmth swell under line 3
      9-15 s    calm resolve: Yaman bansuri answer, soft bells, warm tanpura,
                gentle swell then settle
    BGM fills the tightened gaps so there is never a pause feel or a dip.
Verified: silencedetect max gaps (voice stem and final mix), ebur128
loudness (-14 LUFS, TP <= -1.5), stereo correlation, voice-band dominance
during speech, faster-whisper ASR.

Earlier Madhur variant conclusion (../audio/variant-analysis.json): for slow
narration pitch -4Hz/rate -4% was cleanest-elder (centroid 371 Hz, autocorr
confidence 0.786); superseded here by the premium voice per Suhani.

Run: ~/workspace/geetatalks/work/.venv/bin/python make_audio_15s.py
"""
import glob, json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
DELIVERABLES = os.path.expanduser("~/workspace/geetatalks/deliverables")
VOICE_MP3 = os.path.join(DELIVERABLES, "voice-test-gentle-gravelly.mp3")
TOTAL, LEAD = 15.0, 0.4
SCRIPT = ("मन भागता है, तो क्या तुम हार गए? अर्जुन ने भी यही कहा था। कृष्ण बोले, "
          "अभ्यास और वैराग्य से ही मन ठहरता है। रोज़ लौटो, और धीरे-धीरे छोड़ो।")
CAPTIONS = ["Mann bhaagta hai, toh kya tum haar gaye?",
            "Arjun ne bhi yahi kaha tha.",
            "Krishna bole — abhyaas aur vairaagya se hi mann thaharta hai.",
            "Roz lauto, aur dheere-dheere chhodo."]
rng = np.random.default_rng(635)


def load_voice():
    if not os.path.exists(VOICE_MP3):
        subprocess.run(["/opt/hatch/bin/tts", "speak", "--voice",
                        "avocado_v2:vd_c8_hi_in_49057d8b7764", "--language", "hi",
                        "--text", SCRIPT, "--out", VOICE_MP3], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", VOICE_MP3, "-ar", str(SR),
                    "-ac", "1", "/tmp/v15_voice.wav"], check=True)
    x, _ = sf.read("/tmp/v15_voice.wav", dtype="float64")
    idx = np.where(np.abs(x) > 0.004)[0]
    return x[max(0, idx[0] - int(0.03 * SR)): idx[-1] + int(0.05 * SR)]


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
            runs.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    return runs


def max_gap(x, thr_db=-35.0):
    runs = [b - a for a, b in silence_runs(x, thr_db)]
    return round(max(runs), 2) if runs else 0.0


def tighten(x, thr_db=-35.0, max_gap_s=0.30, keep_s=0.22):
    """Tighten internal silences > max_gap_s to keep_s. Returns (y, cuts, map_fn)
    where map_fn(t) converts raw time to tightened time."""
    cuts = []
    for a, b in silence_runs(x, thr_db):
        if a > 0.05 and b < len(x) / SR - 0.05 and (b - a) > max_gap_s:
            cuts.append((a + keep_s, b))
    if not cuts:
        return x, [], lambda t: t
    out, prev = [], 0
    for a, b in cuts:
        out.append(x[prev:int(a * SR)]); prev = int(b * SR)
    out.append(x[prev:])
    y, fade = out[0], int(0.01 * SR)
    for seg in out[1:]:
        ramp = np.linspace(0, 1, fade)
        y = np.concatenate([y[:-fade],
                            y[-fade:] * (1 - ramp) + seg[:fade] * ramp, seg[fade:]])
    def map_fn(t):
        return t - sum(max(0.0, min(t, b) - a) for a, b in cuts)
    return y, [(round(a, 2), round(b, 2)) for a, b in cuts], map_fn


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


def build_bgm(N, krishna_t, resolve_t, voice_end):
    """Stereo BGM (slight width, correlated), continuous 0-15 s, scene arc."""
    bgm = np.zeros((N, 2))
    SA = 146.83  # D
    def add(x, start, amp, pan=0.0):
        i = int(start * SR); j = min(N, i + len(x))
        if j > i:
            bgm[i:j, 0] += x[:j - i] * amp * np.sqrt(1 - pan)
            bgm[i:j, 1] += x[:j - i] * amp * np.sqrt(1 + pan)
    tt = np.arange(N) / SR
    # soft wind/rain: same filtered noise both channels (correlated), tension
    # section only, swelling gently then dying as Krishna enters
    noise = rng.standard_normal(N)
    wind = sosfilt(butter(2, [250, 1100], btype="band", fs=SR, output="sos"), noise)
    wind /= np.max(np.abs(wind))
    wind_env = (np.clip(tt / 1.2, 0, 1) *
                np.clip((krishna_t + 1.6 - tt) / 2.2, 0, 1) ** 1.5)
    wind_env *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.13 * tt + 1.0)
    bgm[:, 0] += wind * wind_env * 0.030
    bgm[:, 1] += wind * wind_env * 0.026
    # tanpura cycle throughout: minor colour (komal Ga) in tension, warm
    # Sa/Pa/Sa' after Krishna; plucks every 1.5 s keep it continuous
    t, ci = 0.05, 0
    while t < TOTAL - 0.3:
        if t < krishna_t:
            freq = [SA, SA * 1.5, SA * 1.189, SA * 1.5][ci % 4]  # Sa Pa komal-Ga Pa
            amp = 0.075
        else:
            freq = [SA, SA * 1.5, SA * 2, SA * 1.5][ci % 4]
            amp = 0.085
        add(pluck(freq), t, amp, pan=-0.18 if ci % 2 else 0.18)
        t += 1.5; ci += 1
    # sparse tense pluck answers in section 1
    add(pluck(SA * 2 * 1.189, 2.2), 2.1, 0.045, pan=0.15)   # komal Ga'
    add(pluck(SA * 2, 2.2), 3.9, 0.04, pan=-0.15)
    # Krishna enters: bell + bansuri phrase, warmth swell under line 3
    add(bell(587.33), krishna_t - 0.15, 0.11)
    for st, f, d in [(krishna_t + 0.1, 440.0, 1.5), (krishna_t + 1.25, 554.37, 1.5),
                     (krishna_t + 2.4, 587.33, 1.9)]:
        add(bansuri(f, d), st, 0.062, pan=0.1)
    # calm resolve: Yaman bansuri answer (F# = tivra Ma colour), soft bells
    add(bell(440.0), resolve_t + 0.2, 0.07)
    for st, f, d in [(voice_end - 0.4, 587.33, 1.6), (voice_end + 0.95, 493.88, 1.5),
                     (voice_end + 2.25, 440.0, 1.7), (TOTAL - 1.55, 293.66, 1.9)]:
        if st < TOTAL - 0.4:
            add(bansuri(f, d), max(st, 0), 0.068, pan=-0.08)
    add(bell(293.66, 4.0), TOTAL - 2.6, 0.10)
    add(pluck(SA, 3.2, decay=0.9), TOTAL - 2.4, 0.09)
    # emotional swell envelope: rise into Krishna, peak in resolve, settle
    swell = (0.82 + 0.35 * np.exp(-((tt - (krishna_t + 1.8)) / 2.4) ** 2)
             + 0.42 * np.exp(-((tt - (TOTAL - 2.6)) / 2.0) ** 2))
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


def band_energy_db(x, lo=300, hi=3400):
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return 10 * np.log10(sp[(f >= lo) & (f <= hi)].sum() + 1e-12)


def main():
    os.makedirs(HERE, exist_ok=True); os.makedirs(DELIVERABLES, exist_ok=True)
    raw = load_voice()
    # sentence boundaries from raw silences >= 0.3 s (4 caption segments)
    bounds = [0.0]
    for a, b in silence_runs(raw):
        if b - a >= 0.30 and a > 0.5 and b < len(raw) / SR - 0.5:
            bounds.append(b)
    # merge the short "कृष्ण बोले," break into line 3 (segment < 1.5 s)
    seg_starts_raw = []
    for t in bounds:
        if not seg_starts_raw or t - seg_starts_raw[-1] >= 1.5:
            seg_starts_raw.append(t)
    seg_starts_raw = seg_starts_raw[:4]
    tight, cuts, map_fn = tighten(raw)
    voice_line = process_voice(tight)
    N = int(TOTAL * SR)
    voice = np.zeros(N)
    i0 = int(LEAD * SR)
    voice[i0:i0 + len(voice_line)] += voice_line
    voice_end = LEAD + len(voice_line) / SR
    seg_starts = [round(LEAD + map_fn(t), 2) for t in seg_starts_raw]
    krishna_t = seg_starts[2] if len(seg_starts) > 2 else 4.9
    resolve_t = seg_starts[3] if len(seg_starts) > 3 else 9.0

    bgm = build_bgm(N, krishna_t, resolve_t, voice_end)
    # duck BGM ~9 dB under speech, smooth, never gated (fills the gaps)
    venv = np.convolve(np.abs(voice), np.ones(int(0.15 * SR)) / int(0.15 * SR),
                       mode="same")
    duck = 1 - 0.65 * np.clip(venv / 0.04, 0, 1)
    duck = np.convolve(duck, np.ones(int(0.14 * SR)) / int(0.14 * SR), mode="same")
    bgm_ducked = bgm * duck[:, None]
    mix = np.stack([voice, voice], axis=1) + bgm_ducked
    fi, fo = int(0.12 * SR), int(1.1 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix[-fo:] *= (np.linspace(1, 0, fo) ** 1.4)[:, None]
    mix *= 10 ** (-3 / 20) / (np.max(np.abs(mix)) + 1e-9)

    sf.write(os.path.join(HERE, "voice-stem-15s.wav"),
             np.stack([voice, voice], axis=1), SR, subtype="PCM_24")
    sf.write(os.path.join(HERE, "score-stem-15s.wav"), bgm_ducked, SR, subtype="PCM_24")
    sf.write(os.path.join(HERE, "mix-premaster-15s.wav"), mix, SR, subtype="PCM_24")
    loudnorm_two_pass(os.path.join(HERE, "mix-premaster-15s.wav"),
                      os.path.join(HERE, "mix-final-15s.wav"),
                      extra_out=["-ac", "2", "-c:a", "pcm_s24le"])
    loudnorm_two_pass(os.path.join(HERE, "mix-premaster-15s.wav"), "/tmp/v15_ln.wav",
                      extra_out=["-ac", "2", "-c:a", "pcm_s24le"])
    chk = ebur128("/tmp/v15_ln.wav")
    gain = min(-13.7 - chk["integrated_lufs"], -1.2 - (chk["true_peak_dbtp"] or -3))
    test_mp3 = os.path.join(DELIVERABLES, "geetatalks-v2-15s-voice-test.mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "/tmp/v15_ln.wav", "-af",
                    f"volume={gain:.2f}dB", "-ac", "2", "-c:a", "libmp3lame",
                    "-b:a", "192k", test_mp3], check=True)

    # ---- QA
    final, _ = sf.read(os.path.join(HERE, "mix-final-15s.wav"), dtype="float64")
    corr = float(np.corrcoef(final[:, 0], final[:, 1])[0, 1])
    speech = slice(int(LEAD * SR), int(voice_end * SR))
    voice_band = band_energy_db(voice[speech])
    bgm_band = band_energy_db(bgm_ducked[speech, 0])
    caps = []
    for i, c in enumerate(CAPTIONS):
        st = seg_starts[i] if i < len(seg_starts) else round(voice_end, 2)
        en = seg_starts[i + 1] if i + 1 < len(seg_starts) else round(voice_end, 2)
        caps.append({"start": st, "end": en, "caption": c})
    qa = {
        "script_devanagari": SCRIPT,
        "voice": "Muse premium TTS avocado_v2:vd_c8_hi_in_49057d8b7764 "
                 "(gentle gravelly old-man), dry, dual-mono, no reverb",
        "total_s": TOTAL, "voice_start_s": LEAD,
        "voice_end_s": round(voice_end, 2),
        "voice_dur_tightened_s": round(len(voice_line) / SR, 2),
        "raw_internal_silences_35db_s": [round(b - a, 2) for a, b in silence_runs(raw)
                                         if b - a > 0.15],
        "silence_cuts_applied": cuts,
        "max_internal_silence_voice_stem_35db_s": max_gap(voice[int(LEAD * SR):
                                                                int(voice_end * SR)]),
        "max_silence_gap_final_mix_35db_s": max_gap(final[:, 0]),
        "stereo_correlation_final": round(corr, 3),
        "voice_band_dominance_speech_db": round(float(voice_band - bgm_band), 1),
        "bgm_vs_voice_rms_db": round(float(20 * np.log10(
            (np.sqrt(np.mean(bgm_ducked ** 2)) + 1e-12) /
            (np.sqrt(np.mean(voice ** 2)) + 1e-12))), 1),
        "final_ebur128": ebur128(os.path.join(HERE, "mix-final-15s.wav")),
        "mp3_ebur128": ebur128(test_mp3),
        "captions": caps,
    }
    try:
        from faster_whisper import WhisperModel
        snap = sorted(glob.glob(os.path.expanduser(
            "~/.cache/huggingface/hub/models--Systran--faster-whisper-base/snapshots/*/")))[0]
        model = WhisperModel(snap, device="cpu", compute_type="int8")
        segs, info = model.transcribe(
            resample_poly(voice_line, 1, 3).astype(np.float32), language="hi",
            beam_size=5, vad_filter=False, condition_on_previous_text=False)
        qa["asr"] = {"model": "faster-whisper base (cached, int8, hi, beam=5)",
                     "transcript": " ".join(s.text.strip() for s in segs)}
    except Exception as e:  # noqa: BLE001
        qa["asr"] = {"error": f"{type(e).__name__}: {e}"}
    json.dump(qa, open(os.path.join(HERE, "timeline-15s.json"), "w"),
              ensure_ascii=False, indent=2)
    print(json.dumps(qa, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
