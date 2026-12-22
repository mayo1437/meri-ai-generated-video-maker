"""GeetaTalks v4 pipeline tests. Stdlib unittest only: no network, no secrets.

Run: python3 -m unittest discover -s tests -v
ffmpeg-dependent tests skip cleanly when ffmpeg/ffprobe are absent.
"""

import copy
from datetime import datetime, timedelta, timezone
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import audio_pipeline as ap          # noqa: E402
import autopilot_preflight as pre    # noqa: E402
import geetatalks_qa as qa           # noqa: E402
import upload_youtube as up          # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def sample_state():
    return {
        "styles": ["impasto"],
        "schedule_timezone": "Asia/Kolkata",
        "schedule_slots_ist": ["07:00", "13:00", "19:00"],
        "last_scheduled_at": "2026-12-21T14:12:00+05:30",
        "shlokas": [
            {"id": "2.47", "chapter": 2, "verse": 47, "sanskrit": "कर्मण्येवाधिकारस्ते",
             "done": True, "scheduled_slot_ist": "2026-12-21T04:21:00+05:30"},
            {"id": "2.14", "chapter": 2, "verse": 14, "sanskrit": "मात्रास्पर्शास्तु",
             "done": False, "scheduled_slot_ist": "2026-12-21T19:00:00+05:30"},
            {"id": "2.48", "chapter": 2, "verse": 48, "sanskrit": "योगस्थः",
             "done": False, "scheduled_slot_ist": "2026-12-22T07:00:00+05:30"},
        ],
    }


class TestAudioPure(unittest.TestCase):
    def test_voice_lock(self):
        self.assertEqual(ap.validate_voice("hi-IN-MadhurNeural"), "hi-IN-MadhurNeural")
        with self.assertRaises(ValueError):
            ap.validate_voice("hi-IN-SwaraNeural")

    def test_no_dulling_filters(self):
        graph = ap.NARRATION_EQ_FILTER + ap.build_master_filter(30.0, -10.0)
        self.assertNotIn("aecho", graph)
        self.assertNotIn("lowpass", graph)
        self.assertNotIn("8500", graph)

    def test_master_filter_bed_handling(self):
        graph = ap.build_master_filter(31.5, -12.34)
        for token in ("atrim=0:31.500", "volume=-12.34dB", "afade=t=in",
                      "afade=t=out", "sidechaincompress", "apad"):
            self.assertIn(token, graph)

    def test_bed_gain_clamped_both_ways(self):
        # Very quiet bed: raw gain huge -> clamped to max.
        self.assertEqual(ap.bed_gain_db(-20.0, -80.0), ap.BED_GAIN_MAX_DB)
        # Very loud bed: raw gain very negative -> clamped to min.
        self.assertEqual(ap.bed_gain_db(-20.0, 0.0), ap.BED_GAIN_MIN_DB)
        # Normal case: bed lands 22 dB below voice.
        self.assertAlmostEqual(ap.bed_gain_db(-20.0, -30.0), -12.0)

    def test_loudness_targets_and_assertion(self):
        self.assertEqual(ap.TARGET_LUFS, -14.0)
        self.assertEqual(ap.TARGET_FPS, 24)
        ap.assert_loudness(-14.2, -1.6)  # within tolerance: no raise
        with self.assertRaises(RuntimeError):
            ap.assert_loudness(-15.5, -1.6)   # old v3 target must now fail
        with self.assertRaises(RuntimeError):
            ap.assert_loudness(-14.0, -0.5)   # true peak too hot

    def test_parse_loudnorm_json(self):
        text = 'noise\n{\n "input_i": "-20.1", "input_tp": "-3.0"\n}\nmore'
        self.assertEqual(ap.parse_loudnorm_json(text)["input_i"], "-20.1")
        with self.assertRaises(RuntimeError):
            ap.parse_loudnorm_json("no json here")

    def test_parse_lines_requires_devanagari(self):
        lines = ap.parse_lines_text("# comment\n\nकर्म ही पूजा है।\n  फल की चिंता छोड़ो।  \n")
        self.assertEqual(len(lines), 2)
        with self.assertRaises(ValueError):
            ap.parse_lines_text("karma hi pooja hai")
        with self.assertRaises(ValueError):
            ap.parse_lines_text("# only comments\n")

    def test_semantic_timings_from_line_durations(self):
        t = ap.semantic_line_timings([2.0, 3.0], texts=["पहली", "दूसरी"],
                                     pause_s=0.5, tail_s=1.5)
        self.assertEqual(t["lines"][0]["start_s"], 0.0)
        self.assertEqual(t["lines"][0]["end_s"], 2.0)
        self.assertEqual(t["lines"][1]["start_s"], 2.5)
        self.assertEqual(t["lines"][1]["end_s"], 5.5)
        self.assertEqual(t["total_duration_s"], 7.0)
        self.assertEqual(t["fps"], 24)
        self.assertEqual(t["lines"][1]["start_frame"], 60)
        with self.assertRaises(ValueError):
            ap.semantic_line_timings([58.1], tail_s=1.5)  # over 59.5s


class TestSchedulingAndState(unittest.TestCase):
    def test_next_slot_lead_time(self):
        # 06:00 IST: 07:00 slot is only 60 min ahead (<90) -> 13:00.
        now = datetime(2026, 12, 23, 6, 0, tzinfo=IST)
        self.assertEqual(pre.next_publish_slot(now=now),
                         datetime(2026, 12, 23, 13, 0, tzinfo=IST))
        # 05:00 IST: 07:00 is 120 min ahead -> 07:00.
        now = datetime(2026, 12, 23, 5, 0, tzinfo=IST)
        self.assertEqual(pre.next_publish_slot(now=now),
                         datetime(2026, 12, 23, 7, 0, tzinfo=IST))
        # 20:00 IST: next is tomorrow 07:00.
        now = datetime(2026, 12, 23, 20, 0, tzinfo=IST)
        self.assertEqual(pre.next_publish_slot(now=now),
                         datetime(2026, 12, 24, 7, 0, tzinfo=IST))

    def test_next_slot_min_spacing_from_existing(self):
        now = datetime(2026, 12, 23, 5, 0, tzinfo=IST)
        slot = pre.next_publish_slot(now=now,
                                     existing_publish_ats=["2026-12-23T07:00:00+05:30"])
        self.assertEqual(slot, datetime(2026, 12, 23, 13, 0, tzinfo=IST))

    def test_cooldown_future_hole_fixed(self):
        now = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)
        # >3h in the future: v3 let this through; v4 must not.
        active, hours = pre.is_cooldown_active("2026-12-23T10:00:00+00:00", now=now)
        self.assertTrue(active)
        self.assertLess(hours, 0)
        # 5h ago: cooldown over. 2h ago: still active.
        self.assertFalse(pre.is_cooldown_active("2026-12-22T19:00:00+00:00", now=now)[0])
        self.assertTrue(pre.is_cooldown_active("2026-12-22T22:00:00+00:00", now=now)[0])
        self.assertEqual(pre.is_cooldown_active(None, now=now), (False, None))

    def test_parse_dt_naive_is_ist(self):
        dt = pre.parse_dt("2026-12-23T07:00:00")
        self.assertEqual(dt.utcoffset(), timedelta(hours=5, minutes=30))
        self.assertEqual(pre.parse_dt("2026-12-23T01:30:00Z").astimezone(IST).hour, 7)

    def test_state_defaults_idempotent(self):
        data = sample_state()
        pre.ensure_state_defaults(data)
        snapshot = copy.deepcopy(data)
        pre.ensure_state_defaults(data)
        self.assertEqual(data, snapshot)
        done_item, pending = data["shlokas"][0], data["shlokas"][1]
        self.assertEqual(done_item["status"], "uploaded")
        self.assertEqual(pending["status"], "pending")
        for field in ("video_id", "publish_at", "attempts", "script_hash"):
            self.assertIn(field, pending)

    def test_claim_next_idempotent_and_slot(self):
        data = sample_state()
        now = datetime(2026, 12, 23, 5, 0, tzinfo=IST)
        first = pre.claim_next(data, now=now, script_text="कर्म ही पूजा है")
        self.assertEqual(first["id"], "2.14")
        self.assertEqual(first["status"], "claimed")
        self.assertEqual(first["attempts"], 1)
        self.assertEqual(first["publish_at"], "2026-12-23T07:00:00+05:30")
        self.assertEqual(first["script_hash"], pre.script_hash_for("कर्म ही पूजा है"))
        again = pre.claim_next(data, now=now)  # retry resumes same claim
        self.assertIs(again, first)
        self.assertEqual(again["attempts"], 1)

    def test_mark_uploaded_and_failed(self):
        data = sample_state()
        now = datetime(2026, 12, 23, 5, 0, tzinfo=IST)
        claimed = pre.claim_next(data, now=now)
        item = pre.mark_uploaded(data, claimed["id"], "abc123XYZ_-",
                                 claimed["publish_at"], now=now)
        self.assertEqual(item["status"], "uploaded")
        self.assertTrue(item["done"])
        self.assertEqual(item["video_id"], "abc123XYZ_-")
        self.assertEqual(data["last_scheduled_at"], claimed["publish_at"])
        # Idempotent for same video_id; empty video_id rejected.
        self.assertIs(pre.mark_uploaded(data, claimed["id"], "abc123XYZ_-",
                                        claimed["publish_at"], now=now), item)
        with self.assertRaises(ValueError):
            pre.mark_uploaded(data, "2.48", "", "2026-12-23T13:00:00+05:30")
        # Failure releases a claim back to pending.
        nxt = pre.claim_next(data, now=now)
        pre.mark_failed(data, nxt["id"], "render crashed")
        self.assertEqual(nxt["status"], "pending")
        self.assertEqual(nxt["last_error"], "render crashed")

    def test_safe_git_refuses_dirty_and_no_pull(self):
        calls = []

        def dirty_runner(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout=" M file.py\n", stderr="")

        with self.assertRaises(RuntimeError):
            pre.safe_git_update(runner=dirty_runner)
        self.assertEqual(calls, [["git", "status", "--porcelain"]])
        self.assertIn("skipped", pre.safe_git_update(no_pull=True)["git"])

        clean_calls = []

        def clean_runner(cmd, **kw):
            clean_calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        pre.safe_git_update(runner=clean_runner)
        self.assertIn(["git", "fetch", "origin"], clean_calls)
        self.assertIn(["git", "merge", "--ff-only", "@{upstream}"], clean_calls)
        self.assertNotIn("pull", [c[1] for c in clean_calls])

    def test_oauth_check_never_leaks_secrets(self):
        result = pre.check_oauth(env={})
        self.assertFalse(result["ok"])
        self.assertEqual(set(result["missing_env"]), set(pre.REQUIRED_ENV))

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"access_token": "SECRET-VALUE"}).encode()

        env = {k: "dummy" for k in pre.REQUIRED_ENV}
        result = pre.check_oauth(env=env, opener=lambda req: FakeResp())
        self.assertTrue(result["ok"])
        self.assertNotIn("SECRET-VALUE", json.dumps(result))


def good_probe(**overrides):
    probe = {
        "format": {"duration": "42.0"},
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 1080,
             "height": 1920, "pix_fmt": "yuv420p", "avg_frame_rate": "24/1"},
            {"codec_type": "audio", "codec_name": "aac"},
        ],
    }
    probe["streams"][0].update(overrides)
    return probe


class TestUploadValidation(unittest.TestCase):
    def test_title_rules(self):
        self.assertEqual(up.validate_title("Jab Sab Khatam Lage #Shorts"),
                         "Jab Sab Khatam Lage #Shorts")
        # SEO wording with adhyay+shloka words is allowed in titles.
        self.assertEqual(
            up.validate_title("Mann Kyun Nahi Rukta? | Geeta Adhyay 6 Shloka 35 #Shorts"),
            "Mann Kyun Nahi Rukta? | Geeta Adhyay 6 Shloka 35 #Shorts")
        for bad in ("No hashtag ending", "BG 2.47 Seekh #Shorts",
                    "Seekh 2.47 #Shorts", "x" * 90 + " #Shorts", ""):
            with self.assertRaises(up.ValidationError, msg=bad):
                up.validate_title(bad)

    def test_adhyay_validation_and_description_correction(self):
        self.assertEqual(up.validate_adhyay(2), 2)
        self.assertEqual(up.validate_adhyay("18"), 18)
        for bad in (0, 19, "x", 2.5, None):
            with self.assertRaises(up.ValidationError, msg=repr(bad)):
                up.validate_adhyay(bad)
        # Wrong chapter present -> corrected, not duplicated.
        fixed = up.ensure_adhyay_in_description("Seekh\nGeeta Adhyay 5", 2)
        self.assertIn("Geeta Adhyay 2", fixed)
        self.assertNotIn("Adhyay 5", fixed)
        self.assertIn("#GeetaAdhyay2", fixed)
        # Missing -> appended with hashtags.
        added = up.ensure_adhyay_in_description("Seekh", 18)
        self.assertIn("Geeta Adhyay 18", added)
        self.assertIn("GeetaAdhyay18", up.build_tags(18))
        # SEO: shloka-level search phrases in description + tags.
        seo = up.ensure_adhyay_in_description("Seekh", 6, 35)
        self.assertIn("Bhagavad Gita Adhyay 6 Shloka 35", seo)
        self.assertIn("अध्याय 6 श्लोक 35", seo)
        self.assertIn("Chapter 6 Verse 35", seo)
        tags = up.build_tags(6, 35)
        self.assertIn("Bhagavad Gita Chapter 6 Verse 35", tags)
        self.assertIn("Geeta Adhyay 6 Shlok 35", tags)

    def test_publish_at_must_be_future_and_tz_aware(self):
        now = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)
        ok = up.validate_publish_at("2026-12-23T07:00:00+05:30", now=now)
        self.assertTrue(ok.endswith("+05:30"))
        for bad in ("2026-12-23T07:00:00",        # naive
                    "2026-12-22T07:00:00+05:30",  # past
                    "not-a-date"):
            with self.assertRaises(up.ValidationError, msg=bad):
                up.validate_publish_at(bad, now=now)

    def test_probe_validation(self):
        summary = up.validate_video_probe(good_probe())
        self.assertEqual(summary["fps"], 24.0)
        up.validate_video_probe(good_probe(avg_frame_rate="30/1"))
        for overrides in ({"width": 720}, {"height": 1280},
                          {"codec_name": "vp9"}, {"pix_fmt": "yuv422p"},
                          {"avg_frame_rate": "35/1"}):  # old v3 fps must fail
            with self.assertRaises(up.ValidationError, msg=str(overrides)):
                up.validate_video_probe(good_probe(**overrides))
        long_probe = good_probe()
        long_probe["format"]["duration"] = "60.0"
        with self.assertRaises(up.ValidationError):
            up.validate_video_probe(long_probe)
        no_audio = good_probe()
        no_audio["streams"] = no_audio["streams"][:1]
        with self.assertRaises(up.ValidationError):
            up.validate_video_probe(no_audio)

    def test_request_body_language_and_disclosure(self):
        now = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)
        body = up.build_request_body("Seekh #Shorts", "desc",
                                     "2026-12-23T07:00:00+05:30", 2, now=now)
        self.assertEqual(body["snippet"]["defaultLanguage"], "hi")
        self.assertEqual(body["snippet"]["defaultAudioLanguage"], "hi")
        self.assertTrue(body["status"]["containsSyntheticMedia"])
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertIn("Geeta Adhyay 2", body["snippet"]["description"])

    def test_resumable_retry_backoff(self):
        class HttpErr(Exception):
            def __init__(self, status):
                self.resp = type("R", (), {"status": status})()

        class FlakyRequest:
            def __init__(self):
                self.calls = 0

            def next_chunk(self):
                self.calls += 1
                if self.calls < 3:
                    raise HttpErr(503)
                return None, {"id": "vid123"}

        sleeps = []
        result = up.execute_resumable(FlakyRequest(), sleep=sleeps.append)
        self.assertEqual(result["id"], "vid123")
        self.assertEqual(sleeps, [2.0, 4.0])  # exponential backoff

        class FatalRequest:
            def next_chunk(self):
                raise HttpErr(400)

        with self.assertRaises(HttpErr):
            up.execute_resumable(FatalRequest(), sleep=lambda s: None)

    def test_verify_upload(self):
        class FakeList:
            def execute(self):
                return {"items": [{"snippet": {"title": "Seekh #Shorts"},
                                   "status": {"privacyStatus": "private",
                                              "publishAt": "2026-12-23T01:30:00Z",
                                              "containsSyntheticMedia": True}}]}

        class FakeVideos:
            def list(self, **kw):
                return FakeList()

        class FakeYT:
            def videos(self):
                return FakeVideos()

        info = up.verify_upload(FakeYT(), "vid123", expected_title="Seekh #Shorts")
        self.assertEqual(info["url"], "https://www.youtube.com/shorts/vid123")
        with self.assertRaises(RuntimeError):
            up.verify_upload(FakeYT(), "vid123", expected_title="Other #Shorts")


class TestQAParsers(unittest.TestCase):
    def test_blackdetect_parser(self):
        text = ("[blackdetect @ 0x1] black_start:1.0 black_end:2.5 "
                "black_duration:1.5")
        segs = qa.parse_blackdetect(text)
        self.assertEqual(segs, [{"start_s": 1.0, "end_s": 2.5, "duration_s": 1.5}])
        self.assertEqual(qa.parse_blackdetect("clean"), [])

    def test_ebur128_parser(self):
        text = ("[Parsed_ebur128_0] Summary:\n\n  Integrated loudness:\n"
                "    I:         -14.1 LUFS\n    Threshold: -24.0 LUFS\n\n"
                "  True peak:\n    Peak:       -1.8 dBFS\n")
        parsed = qa.parse_ebur128_summary(text)
        self.assertEqual(parsed, {"integrated_lufs": -14.1, "true_peak_dbtp": -1.8})
        checks = qa.evaluate_loudness(-14.1, -1.8)
        self.assertTrue(all(c["ok"] for c in checks))
        self.assertFalse(qa.evaluate_loudness(-15.5, -1.8)[0]["ok"])


class TestRepoFiles(unittest.TestCase):
    def _read(self, name):
        with open(os.path.join(REPO, name), encoding="utf-8") as fh:
            return fh.read()

    def test_setup_sh_contract(self):
        setup = self._read("setup.sh")
        self.assertIn(".venv-geetatalks", setup)
        self.assertIn("requirements-geetatalks.txt", setup)
        self.assertIn("npm ci", setup)
        self.assertIn("Noto Serif Devanagari", setup)
        self.assertIn("playwright-core install chromium", setup)
        self.assertNotIn("git clone", setup)
        # sudo only behind the explicit flag.
        for line in setup.splitlines():
            if "sudo" in line and not line.strip().startswith("#"):
                self.assertIn("INSTALL_SYSTEM_DEPS", setup)
        self.assertIn("--install-system-deps", setup)

    def test_requirements_pinned(self):
        for line in self._read("requirements-geetatalks.txt").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                self.assertIn("==", line, msg=line)

    def test_gitignore_negations_after_broad_ignores(self):
        text = self._read(".gitignore")
        self.assertLess(text.index("**/TREATMENT.md"),
                        text.index("!geetatalks/films/**/TREATMENT.md"))
        for token in ("!geetatalks/films/**/*.srt", "!geetatalks/films/**/poster*.jpg",
                      ".venv-geetatalks/", ".env"):
            self.assertIn(token, text)

    def test_rules_v5(self):
        rules = self._read("AUTOPILOT_RULES.md")
        for token in ("v5", "shadow puppetry", "no repeats", "701", "three candidate structures", "30 fps", "1080",
                      "−14 LUFS", "semantic", "ASR", "contact sheet",
                      "Human approval", "Geeta Adhyay", "fresh"):
            self.assertIn(token.lower(), rules.lower(), msg=token)
        self.assertNotIn("-15.5", rules)
        self.assertNotIn("35 fps", rules)


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not available")
class TestFfmpegIntegration(unittest.TestCase):
    def _tone(self, path, freq, seconds, volume_db=0):
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi",
             "-i", f"sine=frequency={freq}:duration={seconds}:sample_rate=48000",
             "-af", f"volume={volume_db}dB", "-ac", "2", "-loglevel", "error", path],
            check=True)

    def test_master_mix_loops_bed_and_hits_loudness(self):
        with tempfile.TemporaryDirectory() as tmp:
            narration = os.path.join(tmp, "narration.wav")
            bed = os.path.join(tmp, "bed.wav")  # shorter than narration: must loop
            out = os.path.join(tmp, "master.wav")
            self._tone(narration, 220, 4, volume_db=-6)
            self._tone(bed, 110, 1, volume_db=-20)
            result = ap.master_mix(narration, bed, out, tail_s=1.5)
            self.assertAlmostEqual(result["total_duration_s"], 5.5, places=1)
            self.assertLessEqual(abs(result["measured_lufs"] - (-14.0)), 0.5)
            self.assertLessEqual(result["measured_true_peak_dbtp"], -1.45)
            self.assertAlmostEqual(ap.probe_duration_s(out), 5.5, delta=0.2)

    def test_qa_and_contact_sheet_and_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = os.path.join(tmp, "film.mp4")
            subprocess.run(
                ["ffmpeg", "-y",
                 "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=24:duration=3",
                 "-f", "lavfi", "-i", "sine=frequency=220:duration=3:sample_rate=48000",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
                 "-c:a", "aac", "-ac", "2", "-shortest", "-loglevel", "error", video],
                check=True)
            sheet = os.path.join(tmp, "sheet.jpg")
            result = qa.run_qa(video, contact_sheet=sheet)
            probe_check = next(c for c in result["checks"] if c["name"] == "ffprobe_format")
            self.assertTrue(probe_check["ok"], probe_check["detail"])
            self.assertTrue(os.path.isfile(sheet) and os.path.getsize(sheet) > 0)

            future = (datetime.now(IST) + timedelta(days=1)).replace(
                hour=7, minute=0, second=0, microsecond=0).isoformat()
            dry = up.upload_video(video, "Seekh #Shorts", "desc", future, 2,
                                  dry_run=True)
            self.assertTrue(dry["dry_run"])
            self.assertEqual(dry["probe"]["width"], 1080)
            self.assertIn("Geeta Adhyay 2", dry["body"]["snippet"]["description"])


if __name__ == "__main__":
    unittest.main()
