#!/usr/bin/env python3
"""GeetaTalks QA gate (v2). Catches the v1 rejection causes:
   - dead/static seconds (incl. uniform brightness drift masquerading as motion)
   - decorrelated stereo (reverb wash burying the dry voice -> 'echoing')
   - muddy spectrum, long pause tails, loudness/true-peak, black frames, specs

Usage:  python3 qa_v2.py <file.mp4> [--line-ends 4.47,11.13,...] [--json-out qa.json]
        [--allow-tail]   # exempt the final second from the motion floor
Exit:   0 = PASS, 1 = FAIL (any FAIL line), 2 = could not analyse.
Deps:   ffmpeg/ffprobe on PATH, numpy. No cv2 needed.
"""
import argparse, json, re, subprocess, sys
import numpy as np

# ---- thresholds (see README notes in report; tune here, one place) ----
T = dict(
    width=1080, height=1920, min_fps=23.0, max_fps=31.0,
    min_dur=15.0, max_dur=75.0,
    lufs_lo=-16.0, lufs_hi=-12.0, tp_max=-1.0,          # YouTube-ish -14 LUFS
    corr_fail=0.45, corr_warn=0.65,                       # overall L/R correlation
    win_corr_fail=0.40,                                   # median 100ms loud-window corr
    side_mid_fail=0.75,                                   # side RMS / mid RMS
    mud500_warn=70.0, mud250_fail=42.0,                   # % energy <500 / <250 Hz
    bright2k_warn=5.0, bright2k_fail=2.0,                 # % energy >2 kHz
    tail_decay_fail_db=8.0, tail_decay_warn_db=13.0,      # pause tail vs speech ref
    tail_abs_fail_dbfs=-34.0,                             # tail RMS ceiling (with slow decay)
    # per-second motion floor: ALL must hold every second
    mad_median_min=0.80,      # median frame-to-frame mean|diff| (0-255, 180x320 gray)
    pct10_min=2.0,            # mean % pixels changing >10/255 per frame
    pct25_min=0.50,           # mean % pixels changing >25/255 per frame (strong motion;
                              #   a raking-light sweep scores ~0.1 here -> correctly fails)
    # sub-second dead window: 0.5s with almost nothing happening
    half_pct10_min=1.0, half_pct25_min=0.25,
    black_min_dur=0.5,
)

results = []  # (status, name, detail)
def report(status, name, detail):
    results.append((status, name, detail))
    print(f"[{status}] {name}: {detail}")
def ok(name, detail):   report("PASS", name, detail)
def warn(name, detail): report("WARN", name, detail)
def fail(name, detail): report("FAIL", name, detail)

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

# ---------------------------------------------------------------- specs
def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
             "-of", "json", path])
    if r.returncode != 0:
        print(f"ffprobe failed: {r.stderr.strip()}"); sys.exit(2)
    return json.loads(r.stdout)

def check_specs(p):
    vs = [s for s in p["streams"] if s["codec_type"] == "video"]
    aus = [s for s in p["streams"] if s["codec_type"] == "audio"]
    dur = float(p["format"]["duration"])
    info = {"duration_s": round(dur, 3)}
    if not vs: fail("specs.video", "no video stream"); return info, None
    v = vs[0]
    num, den = v["avg_frame_rate"].split("/"); fps = float(num) / float(den)
    info.update(width=v["width"], height=v["height"], fps=round(fps, 3),
                vcodec=v["codec_name"], pix_fmt=v.get("pix_fmt"))
    if (v["width"], v["height"]) == (T["width"], T["height"]):
        ok("specs.resolution", f'{v["width"]}x{v["height"]}')
    else:
        fail("specs.resolution", f'{v["width"]}x{v["height"]} != {T["width"]}x{T["height"]}')
    if T["min_fps"] <= fps <= T["max_fps"]:
        ok("specs.fps", f"{fps:.2f}")
    else:
        fail("specs.fps", f"{fps:.2f} outside {T['min_fps']}-{T['max_fps']}")
    if T["min_dur"] <= dur <= T["max_dur"]:
        ok("specs.duration", f"{dur:.2f}s")
    else:
        fail("specs.duration", f"{dur:.2f}s outside {T['min_dur']}-{T['max_dur']}s")
    if not aus:
        fail("specs.audio", "no audio stream"); return info, fps
    a = aus[0]
    info.update(acodec=a["codec_name"], sample_rate=int(a["sample_rate"]),
                channels=a["channels"])
    if a["channels"] == 2 and int(a["sample_rate"]) >= 44100:
        ok("specs.audio", f'{a["codec_name"]} {a["sample_rate"]}Hz {a["channels"]}ch')
    else:
        fail("specs.audio", f'{a["codec_name"]} {a["sample_rate"]}Hz {a["channels"]}ch (want stereo >=44.1k)')
    return info, fps

def check_black(path):
    r = run(["ffmpeg", "-nostdin", "-i", path, "-vf",
             f'blackdetect=d={T["black_min_dur"]}:pix_th=0.10', "-an", "-f", "null", "-"])
    segs = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)
    if segs:
        fail("video.blackdetect", f"{len(segs)} black segment(s) >= {T['black_min_dur']}s: " +
             ", ".join(f"{float(a):.1f}-{float(b):.1f}s" for a, b in segs))
    else:
        ok("video.blackdetect", f"no black segment >= {T['black_min_dur']}s")
    return [{"start": float(a), "end": float(b)} for a, b in segs]

# ---------------------------------------------------------------- motion
def motion(path, fps, allow_tail):
    W, H = 180, 320
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf",
                             f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                            stdout=subprocess.PIPE)
    frame_bytes = W * H
    prev, mad, p10, p25 = None, [], [], []
    while True:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes: break
        cur = np.frombuffer(buf, dtype=np.uint8).reshape(H, W).astype(np.int16)
        if prev is not None:
            d = np.abs(cur - prev)
            mad.append(d.mean()); p10.append((d > 10).mean() * 100); p25.append((d > 25).mean() * 100)
        prev = cur
    proc.wait()
    mad, p10, p25 = map(np.array, (mad, p10, p25))
    fpi = int(round(fps))  # frames per second
    per_sec, bad_secs = [], []
    n_sec = len(mad) // fpi
    for s in range(n_sec):
        i = slice(s * fpi, (s + 1) * fpi)
        row = {"sec": s, "mad_mean": round(float(mad[i].mean()), 3),
               "mad_median": round(float(np.median(mad[i])), 3),
               "pct_gt10": round(float(p10[i].mean()), 2),
               "pct_gt25": round(float(p25[i].mean()), 2)}
        reasons = []
        if row["mad_median"] < T["mad_median_min"]: reasons.append(f'medianMAD {row["mad_median"]}<{T["mad_median_min"]}')
        if row["pct_gt10"] < T["pct10_min"]:        reasons.append(f'pct>10 {row["pct_gt10"]}%<{T["pct10_min"]}%')
        if row["pct_gt25"] < T["pct25_min"]:        reasons.append(f'pct>25 {row["pct25_min"] if False else row["pct_gt25"]}%<{T["pct25_min"]}%')
        row["ok"] = not reasons; row["reasons"] = reasons
        per_sec.append(row)
        if reasons and not (allow_tail and s == n_sec - 1):
            bad_secs.append(s)
    print("  motion/sec: sec  madMean madMed  pct>10  pct>25")
    for r in per_sec:
        mark = "" if r["ok"] else "  <-- BELOW FLOOR: " + "; ".join(r["reasons"])
        print(f'    {r["sec"]:3d}      {r["mad_mean"]:6.2f} {r["mad_median"]:6.2f}  {r["pct_gt10"]:5.2f}%  {r["pct_gt25"]:5.2f}%{mark}')
    if bad_secs:
        fail("video.motion_floor", f"{len(bad_secs)}/{n_sec} seconds below floor: {bad_secs}")
    else:
        ok("video.motion_floor", f"all {n_sec} seconds >= floor (medianMAD>={T['mad_median_min']}, pct>10>={T['pct10_min']}%, pct>25>={T['pct25_min']}%)")
    # sub-second dead windows (catches transition-inflated seconds)
    half = max(1, fpi // 2); dead = []
    for h in range(len(mad) // half):
        i = slice(h * half, (h + 1) * half)
        if p10[i].mean() < T["half_pct10_min"] and p25[i].mean() < T["half_pct25_min"]:
            dead.append(round(h * half / fps, 1))
    if dead:
        fail("video.dead_half_seconds", f"{len(dead)} dead 0.5s window(s) starting at {dead}s "
             f"(pct>10<{T['half_pct10_min']}% and pct>25<{T['half_pct25_min']}%)")
    else:
        ok("video.dead_half_seconds", "no dead 0.5s window")
    return {"per_second": per_sec, "bad_seconds": bad_secs, "dead_half_second_starts": dead,
            "mad_mean_overall": round(float(mad.mean()), 3) if len(mad) else None}

# ---------------------------------------------------------------- audio
def load_audio(path, sr=48000):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2",
                        "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if not r.stdout: return None, sr
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float64), sr

def check_loudness(path):
    r = run(["ffmpeg", "-nostdin", "-i", path, "-vn", "-af", "ebur128=peak=true",
             "-f", "null", "-"])
    # summary block is last; per-frame lines also contain "I:" (starts at -70)
    ms = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    m = ms[-1] if ms else None
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    lra = re.search(r"LRA:\s+([\d.]+) LU", r.stderr)
    out = {}
    if m:
        lufs = float(m); out["integrated_lufs"] = lufs
        (ok if T["lufs_lo"] <= lufs <= T["lufs_hi"] else fail)(
            "audio.loudness", f"{lufs} LUFS (want {T['lufs_lo']}..{T['lufs_hi']})")
    else:
        fail("audio.loudness", "ebur128 summary not parsed")
    if tp:
        peak = float(tp.group(1)); out["true_peak_dbtp"] = peak
        (ok if peak <= T["tp_max"] else fail)(
            "audio.true_peak", f"{peak} dBTP (want <= {T['tp_max']})")
    if lra: out["lra_lu"] = float(lra.group(1))
    return out

def rms_db(x):
    return float(20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12))

def check_audio(x, sr, line_ends):
    L, R = x[:, 0], x[:, 1]
    out = {}
    corr = float(np.corrcoef(L, R)[0, 1]); out["stereo_corr"] = round(corr, 4)
    if corr < T["corr_fail"]:
        fail("audio.stereo_correlation", f"{corr:.3f} < {T['corr_fail']} — channels decorrelated; "
             "dry voice is not centred/solid (reverb wash / stereo smear). Mono playback will collapse.")
    elif corr < T["corr_warn"]:
        warn("audio.stereo_correlation", f"{corr:.3f} (want >= {T['corr_warn']} for centred voice)")
    else:
        ok("audio.stereo_correlation", f"{corr:.3f}")
    mid, side = (L + R) / 2, (L - R) / 2
    ratio = float(np.sqrt((side ** 2).mean()) / (np.sqrt((mid ** 2).mean()) + 1e-12))
    out["side_mid_ratio"] = round(ratio, 3)
    out["mid_rms_dbfs"], out["side_rms_dbfs"] = round(rms_db(mid), 1), round(rms_db(side), 1)
    (fail if ratio > T["side_mid_fail"] else ok)(
        "audio.side_mid", f"side/mid RMS {ratio:.2f} (mid {out['mid_rms_dbfs']} dBFS, side {out['side_rms_dbfs']} dBFS; fail > {T['side_mid_fail']})")
    # 100 ms loud-window correlation
    w = sr // 10; cs = []
    for i in range(0, len(x) - w, w):
        seg = x[i:i + w]
        if np.sqrt((seg ** 2).mean()) > 0.03 and seg[:, 0].std() > 1e-6 and seg[:, 1].std() > 1e-6:
            cs.append(np.corrcoef(seg[:, 0], seg[:, 1])[0, 1])
    if cs:
        med = float(np.median(cs)); out["window_corr_median"] = round(med, 3)
        out["window_corr_frac_below_0.3"] = round(float((np.array(cs) < 0.3).mean()), 3)
        (fail if med < T["win_corr_fail"] else ok)(
            "audio.window_correlation", f"median 100ms loud-window corr {med:.3f} over {len(cs)} windows "
            f"({out['window_corr_frac_below_0.3']*100:.0f}% of windows < 0.3; fail median < {T['win_corr_fail']})")
    # spectrum / muddiness (mono sum; note: decorrelated content cancels here, so
    # also report per-channel average spectrum)
    def band_shares(sig):
        m = sig * np.hanning(len(sig)); S = np.abs(np.fft.rfft(m)) ** 2
        f = np.fft.rfftfreq(len(sig), 1 / sr); tot = S[(f >= 20) & (f < 12000)].sum() + 1e-20
        return {f"{lo}-{hi}": round(float(100 * S[(f >= lo) & (f < hi)].sum() / tot), 1)
                for lo, hi in [(20, 80), (80, 160), (160, 250), (250, 500),
                               (500, 2000), (2000, 5000), (5000, 12000)]}
    bL, bR = band_shares(L), band_shares(R)
    bands = {k: round((bL[k] + bR[k]) / 2, 1) for k in bL}
    out["band_energy_pct"] = bands
    lt250 = bands["20-80"] + bands["80-160"] + bands["160-250"]
    lt500 = lt250 + bands["250-500"]; gt2k = bands["2000-5000"] + bands["5000-12000"]
    out.update(lt250_pct=round(lt250, 1), lt500_pct=round(lt500, 1), gt2k_pct=round(gt2k, 1))
    detail = f"<250Hz {lt250:.1f}%, <500Hz {lt500:.1f}%, >2kHz {gt2k:.1f}%  bands={bands}"
    if lt250 > T["mud250_fail"] or gt2k < T["bright2k_fail"]:
        fail("audio.spectrum_mud", detail)
    elif lt500 > T["mud500_warn"] or gt2k < T["bright2k_warn"]:
        warn("audio.spectrum_mud", detail + " — low-heavy/dull; check chest EQ, drone, pitch-down, wet band")
    else:
        ok("audio.spectrum_mud", detail)
    # pause tails
    ends = line_ends or auto_line_ends(x, sr)
    tails = []
    for e in ends:
        ref = max((rms_db(x[int((e - 0.6 + k * 0.1) * sr):int((e - 0.5 + k * 0.1) * sr)])
                   for k in range(6) if e - 0.6 + k * 0.1 >= 0), default=None)
        t1 = rms_db(x[int((e + 0.10) * sr):int((e + 0.25) * sr)]) if e + 0.25 < len(x) / sr else None
        t2 = rms_db(x[int((e + 0.30) * sr):int((e + 0.50) * sr)]) if e + 0.50 < len(x) / sr else None
        if ref is None or t2 is None: continue
        tails.append({"end_s": round(e, 3), "ref_dbfs": round(ref, 1),
                      "tail_100_250ms_dbfs": round(t1, 1) if t1 is not None else None,
                      "tail_300_500ms_dbfs": round(t2, 1), "decay_db": round(ref - t2, 1)})
    out["pause_tails"] = tails
    if tails:
        worst = min(tails, key=lambda t: t["decay_db"])
        detail = "; ".join(f'@{t["end_s"]}s decay {t["decay_db"]}dB tail {t["tail_300_500ms_dbfs"]}dBFS' for t in tails)
        if worst["decay_db"] < T["tail_decay_fail_db"] and worst["tail_300_500ms_dbfs"] > T["tail_abs_fail_dbfs"]:
            fail("audio.pause_tails", detail)
        elif worst["decay_db"] < T["tail_decay_warn_db"]:
            warn("audio.pause_tails", detail + " — slow decay / score+reverb filling pauses")
        else:
            ok("audio.pause_tails", detail)
    else:
        warn("audio.pause_tails", "no line ends given/detected; pass --line-ends")
    out["peak_dbfs"] = round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 2)
    return out

def auto_line_ends(x, sr):
    """Heuristic: 100ms RMS drops >=10dB below recent speech and stays low >=0.4s."""
    w = sr // 10
    env = np.array([rms_db(x[i:i + w]) for i in range(0, len(x) - w, w)])
    ends, i = [], 6
    while i < len(env) - 4:
        ref = env[max(0, i - 6):i].max()
        if ref > -28 and env[i:i + 4].max() < ref - 10:
            ends.append(round(i * 0.1, 2)); i += 10
        else:
            i += 1
    return ends

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mp4")
    ap.add_argument("--line-ends", default="", help="comma-separated speech end times (s)")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--allow-tail", action="store_true", help="exempt final second from motion floor")
    a = ap.parse_args()
    print(f"QA: {a.mp4}")
    summary = {"file": a.mp4, "thresholds": T}
    summary["specs"], fps = check_specs(probe(a.mp4))
    summary["black_segments"] = check_black(a.mp4)
    summary["motion"] = motion(a.mp4, fps or 24.0, a.allow_tail)
    summary["loudness"] = check_loudness(a.mp4)
    x, sr = load_audio(a.mp4)
    if x is None or len(x) == 0:
        fail("audio.decode", "could not decode audio")
    else:
        ends = [float(v) for v in a.line_ends.split(",") if v.strip()] or None
        summary["audio"] = check_audio(x, sr, ends)
    n_fail = sum(1 for s, _, _ in results if s == "FAIL")
    n_warn = sum(1 for s, _, _ in results if s == "WARN")
    summary["verdict"] = "FAIL" if n_fail else "PASS"
    summary["checks"] = [{"status": s, "name": n, "detail": d} for s, n, d in results]
    print(f"\nVERDICT: {summary['verdict']}  ({n_fail} FAIL, {n_warn} WARN, "
          f"{sum(1 for s,_,_ in results if s=='PASS')} PASS)")
    print("---JSON---")
    print(json.dumps(summary, indent=1))
    if a.json_out:
        with open(a.json_out, "w") as f: json.dump(summary, f, indent=1)
        print(f"json written: {a.json_out}", file=sys.stderr)
    sys.exit(1 if n_fail else 0)

if __name__ == "__main__":
    main()
