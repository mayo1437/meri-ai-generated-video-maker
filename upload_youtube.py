#!/usr/bin/env python3
"""Upload and schedule one GeetaTalks YouTube Short (v4, human-approved only).

Validates everything BEFORE any credential is touched:
- ffprobe: 1080x1920, <= 59.5s, H.264 yuv420p, 24 or 30 fps, audio present.
- publish_at: tz-aware and in the future.
- title: <= 95 chars, ends with #Shorts, no robotic verse codes on the
  title/screen (BG 2.47 / Chapter 2 / Verse 20 ...).
- adhyay: integer 1-18; description is corrected to carry the right
  "Geeta Adhyay N" label + hashtags.

Upload: resumable chunks (video/mp4), exponential-backoff retries on
transient failures, defaultLanguage/defaultAudioLanguage "hi",
containsSyntheticMedia disclosure, and a post-upload verify read-back.

--dry-run validates and prints the exact request body with NO
credentials and NO network. This module never uploads on import, and
the CLI must only be run after human approval of the finished film
(AUTOPILOT_RULES.md v4).

Usage:
    python3 upload_youtube.py <video.mp4> "<title #Shorts>" "<description>" \
        "<publish_at_iso8601>" --adhyay <1-18> [--dry-run]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import logging
import os
import re
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

logger = logging.getLogger("upload_youtube")

TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]
CATEGORY_ID = "22"  # People & Blogs
CHUNK_SIZE = 8 * 1024 * 1024
MAX_TITLE_CHARS = 95
MAX_DURATION_S = 59.5
EXPECTED_WIDTH, EXPECTED_HEIGHT = 1080, 1920
ALLOWED_FPS = (24, 30)
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
BASE_TAGS = ["Bhagavad Gita", "BhagavadGita", "Geeta", "Gita", "Shri Krishna",
             "ShriKrishna", "Krishna Updesh", "GeetaTalks", "Geeta Adhyay",
             "Gita Shloka", "Geeta Shlok", "Gita Saar", "Shloka Meaning Hindi",
             "Shorts", "Spirituality", "Hindi Motivation", "Sanatan Dharma"]
ADHYAY_NAMES = {1:"Arjuna Vishada Yoga",2:"Sankhya Yoga",3:"Karma Yoga",
 4:"Jnana Karma Sannyasa Yoga",5:"Karma Sannyasa Yoga",6:"Dhyana Yoga",
 7:"Jnana Vijnana Yoga",8:"Akshara Brahma Yoga",9:"Raja Vidya Raja Guhya Yoga",
 10:"Vibhuti Yoga",11:"Vishvarupa Darshana Yoga",12:"Bhakti Yoga",
 13:"Kshetra Kshetrajna Vibhaga Yoga",14:"Gunatraya Vibhaga Yoga",
 15:"Purushottama Yoga",16:"Daivasura Sampad Vibhaga Yoga",
 17:"Shraddhatraya Vibhaga Yoga",18:"Moksha Sannyasa Yoga"}
ADHYAY_PATTERN = re.compile(r"\b(?:Geeta|Gita)\s+Adhyay\s+(\d{1,2})\b", re.IGNORECASE)
FORBIDDEN_TITLE_PATTERNS = (
    re.compile(r"\bBG\s*\d+\.\d+\b", re.IGNORECASE),
    re.compile(r"\b(?:Geeta|Gita)\s+\d+\.\d+\b", re.IGNORECASE),
    re.compile(r"\b\d{1,2}\.\d{1,3}\b"),  # bare verse code like 2.47
)


class ValidationError(ValueError):
    """Input failed validation; nothing was uploaded."""


# ---------------------------------------------------------------- validation

def validate_title(title: str) -> str:
    title = (title or "").strip()
    if not title:
        raise ValidationError("Title must not be empty.")
    if len(title) > MAX_TITLE_CHARS:
        raise ValidationError(
            f"Title is {len(title)} chars; max is {MAX_TITLE_CHARS}. Shorten it.")
    if not title.endswith("#Shorts"):
        raise ValidationError("Title must end with '#Shorts'.")
    for pat in FORBIDDEN_TITLE_PATTERNS:
        if pat.search(title):
            raise ValidationError(
                f"Title contains a robotic verse code ({pat.pattern!r}): {title!r}. "
                "Use hook + 'Geeta Adhyay N Shloka M' wording instead.")
    return title


def validate_adhyay(adhyay) -> int:
    try:
        value = int(adhyay)
    except (TypeError, ValueError):
        raise ValidationError(f"Adhyay must be an integer 1-18, got {adhyay!r}.") from None
    if str(adhyay).strip() != str(value) or not (1 <= value <= 18):
        raise ValidationError(f"Adhyay must be an integer 1-18, got {adhyay!r}.")
    return value


def validate_shloka(shloka) -> int | None:
    if shloka is None:
        return None
    try:
        value = int(shloka)
    except (TypeError, ValueError):
        raise ValidationError(f"Shloka must be a positive integer, got {shloka!r}.") from None
    if str(shloka).strip() != str(value) or not (1 <= value <= 100):
        raise ValidationError(f"Shloka must be 1-100, got {shloka!r}.")
    return value


def ensure_adhyay_in_description(description: str, adhyay: int,
                                 shloka: int | None = None) -> str:
    """Ensure the description carries the CORRECT 'Geeta Adhyay N'.

    A wrong chapter number already present is corrected, not duplicated.
    """
    adhyay = validate_adhyay(adhyay)
    shloka = validate_shloka(shloka)
    label = f"Geeta Adhyay {adhyay}" + (f" Shloka {shloka}" if shloka else "")
    hashtags = (f"#BhagavadGita #GeetaAdhyay{adhyay} #GitaShloka "
                f"#KrishnaUpdesh #GitaSaar #ShriKrishna #GeetaTalks #Shorts")
    desc = (description or "").strip()
    # SEO header: exact phrases people search, in English, Hinglish and
    # Devanagari, in the first lines YouTube indexes hardest.
    if shloka and "Bhagavad Gita Adhyay" not in desc:
        name = ADHYAY_NAMES.get(adhyay, "")
        header = (f"Bhagavad Gita Adhyay {adhyay} Shloka {shloka} | "
                  f"Geeta Adhyay {adhyay} Shlok {shloka} Arth Hindi Mein | "
                  f"Chapter {adhyay} Verse {shloka} Meaning\n"
                  f"श्रीमद्भगवद्गीता अध्याय {adhyay} श्लोक {shloka} अर्थ | "
                  f"{name} | श्रीकृष्ण उपदेश | गीता सार")
        desc = f"{header}\n\n{desc}" if desc else header
    if ADHYAY_PATTERN.search(desc):
        desc = ADHYAY_PATTERN.sub(
            lambda m: m.group(0) if int(m.group(1)) == adhyay
            else f"Geeta Adhyay {adhyay}", desc)
        if f"#GeetaAdhyay{adhyay}" not in desc:
            desc = f"{desc}\n\n{hashtags}"
        return desc
    if desc:
        return f"{desc}\n\n{label} · {hashtags}"
    return f"{label} · {hashtags}"


def build_tags(adhyay: int, shloka: int | None = None) -> list[str]:
    adhyay = validate_adhyay(adhyay)
    shloka = validate_shloka(shloka)
    tags = list(BASE_TAGS)
    extras = [f"Geeta Adhyay {adhyay}", f"Gita Adhyay {adhyay}",
              f"Bhagavad Gita Chapter {adhyay}", f"GeetaAdhyay{adhyay}"]
    if shloka:
        extras += [f"Bhagavad Gita Adhyay {adhyay} Shloka {shloka}",
                   f"Geeta Adhyay {adhyay} Shlok {shloka}",
                   f"Bhagavad Gita Chapter {adhyay} Verse {shloka}",
                   f"Gita {adhyay}.{shloka}", f"Geeta {adhyay}.{shloka}",
                   f"Bhagavad Gita {adhyay}.{shloka} meaning",
                   f"Adhyay {adhyay} Shloka {shloka} arth"]
    for extra in extras:
        if extra not in tags:
            tags.append(extra)
    return tags


def validate_publish_at(publish_at: str, now: datetime | None = None) -> str:
    """Require a tz-aware, future publish time. Returns normalised ISO8601."""
    text = str(publish_at or "").strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise ValidationError(f"publish_at is not ISO8601: {publish_at!r}") from None
    if dt.tzinfo is None:
        raise ValidationError(
            "publish_at must be timezone-aware (e.g. 2026-12-23T07:00:00+05:30).")
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if dt.astimezone(timezone.utc) <= now_utc:
        raise ValidationError(
            f"publish_at {text} is not in the future. Pick the next "
            "07/13/19 IST slot at least 90 minutes ahead (autopilot_preflight).")
    return dt.astimezone(ZoneInfo("Asia/Kolkata")).isoformat()


def _parse_fps(rate: str | None) -> float:
    if not rate:
        return 0.0
    try:
        if "/" in rate:
            num, den = rate.split("/", 1)
            return float(num) / float(den) if float(den) else 0.0
        return float(rate)
    except ValueError:
        return 0.0


def validate_video_probe(probe: dict) -> dict:
    """Pure validation of an ffprobe JSON dict. Returns a summary or raises."""
    streams = probe.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise ValidationError("No video stream found (ffprobe).")
    if audio is None:
        raise ValidationError("No audio stream found; narration audio is required.")
    try:
        duration = float((probe.get("format") or {}).get("duration") or video.get("duration"))
    except (TypeError, ValueError):
        raise ValidationError("Could not read duration from ffprobe.") from None
    if duration <= 0 or duration > MAX_DURATION_S:
        raise ValidationError(
            f"Duration {duration:.2f}s must be > 0 and <= {MAX_DURATION_S}s.")
    width, height = int(video.get("width") or 0), int(video.get("height") or 0)
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValidationError(
            f"Resolution {width}x{height} must be {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}.")
    if video.get("codec_name") != "h264":
        raise ValidationError(f"Video codec {video.get('codec_name')!r} must be 'h264'.")
    if video.get("pix_fmt") != "yuv420p":
        raise ValidationError(f"Pixel format {video.get('pix_fmt')!r} must be 'yuv420p'.")
    fps = _parse_fps(video.get("avg_frame_rate") or video.get("r_frame_rate"))
    if round(fps) not in ALLOWED_FPS:
        raise ValidationError(f"Frame rate {fps:.3f} fps must be 24 or 30 fps.")
    return {
        "duration_s": round(duration, 3),
        "width": width, "height": height,
        "codec": video.get("codec_name"), "pix_fmt": video.get("pix_fmt"),
        "fps": round(fps, 3), "audio_codec": audio.get("codec_name"),
    }


def probe_video(video_path: str) -> dict:
    if not os.path.isfile(video_path):
        raise ValidationError(f"Video file not found: {video_path}")
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", video_path],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise ValidationError(f"ffprobe failed for {video_path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def build_request_body(title: str, description: str, publish_at: str,
                       adhyay: int, now: datetime | None = None,
                       shloka: int | None = None) -> dict:
    adhyay = validate_adhyay(adhyay)
    return {
        "snippet": {
            "title": validate_title(title),
            "description": ensure_adhyay_in_description(description, adhyay, shloka),
            "tags": build_tags(adhyay, shloka),
            "categoryId": CATEGORY_ID,
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": validate_publish_at(publish_at, now=now),
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }


# ---------------------------------------------------------------- upload

def _http_status(exc: BaseException) -> int | None:
    resp = getattr(exc, "resp", None)
    status = getattr(resp, "status", None)
    return int(status) if status is not None else None


def execute_resumable(request, max_retries: int = 5, sleep=time.sleep,
                      on_progress=None) -> dict:
    """Drive a resumable upload request with exponential-backoff retries.

    Transient HTTP 429/5xx and connection errors retry the SAME request
    (resumable session continues); other errors raise immediately.
    """
    attempt = 0
    while True:
        try:
            status, response = request.next_chunk()
        except Exception as exc:  # HttpError / connection errors, duck-typed
            code = _http_status(exc)
            retryable = code in RETRYABLE_STATUSES or isinstance(
                exc, (ConnectionError, TimeoutError, OSError))
            if not retryable or attempt >= max_retries:
                raise
            delay = min(60.0, (2 ** attempt) * 2.0)
            logger.warning("Upload chunk failed (%s); retry %d/%d in %.0fs",
                           code or type(exc).__name__, attempt + 1, max_retries, delay)
            sleep(delay)
            attempt += 1
            continue
        if status is not None and on_progress is not None:
            on_progress(status)
        if response is not None:
            return response


def verify_upload(youtube, video_id: str, expected_title: str | None = None) -> dict:
    """Read the uploaded video back and confirm it exists as scheduled."""
    resp = youtube.videos().list(part="snippet,status", id=video_id).execute()
    items = resp.get("items") or []
    if not items:
        raise RuntimeError(f"Post-upload verify failed: video {video_id} not found.")
    item = items[0]
    snippet, status = item.get("snippet") or {}, item.get("status") or {}
    if expected_title and snippet.get("title") != expected_title:
        raise RuntimeError(
            f"Post-upload verify failed: title mismatch "
            f"({snippet.get('title')!r} != {expected_title!r}).")
    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/shorts/{video_id}",
        "title": snippet.get("title"),
        "privacy_status": status.get("privacyStatus"),
        "publish_at": status.get("publishAt"),
        "contains_synthetic_media": status.get("containsSyntheticMedia"),
    }


def build_youtube_client():
    """Lazy google imports: validation/dry-run need no google packages."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    missing = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
               if not os.environ.get(k, "").strip()]
    if missing:
        raise RuntimeError(f"Missing environment variable(s): {', '.join(missing)}")
    credentials = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"].strip(),
        token_uri=TOKEN_URI,
        client_id=os.environ["YT_CLIENT_ID"].strip(),
        client_secret=os.environ["YT_CLIENT_SECRET"].strip(),
        scopes=SCOPES,
    )
    try:
        credentials.refresh(Request())
    except RefreshError as exc:
        raise RuntimeError(f"Failed to refresh YouTube OAuth token: {exc}") from exc
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def upload_video(video_path: str, title: str, description: str, publish_at: str,
                 adhyay: int, dry_run: bool = False, youtube=None,
                 now: datetime | None = None, shloka: int | None = None) -> dict:
    """Validate, then (unless dry_run) resumable-upload + verify.

    Returns {"dry_run": True, "body": ..., "probe": ...} for dry runs,
    otherwise the verify_upload() summary including video_id/url.
    """
    body = build_request_body(title, description, publish_at, adhyay, now=now, shloka=shloka)
    probe_summary = validate_video_probe(probe_video(video_path))
    if dry_run:
        return {"dry_run": True, "body": body, "probe": probe_summary,
                "note": "No credentials used, nothing uploaded."}

    from googleapiclient.http import MediaFileUpload

    client = youtube or build_youtube_client()
    media = MediaFileUpload(video_path, mimetype="video/mp4",
                            chunksize=CHUNK_SIZE, resumable=True)
    request = client.videos().insert(part="snippet,status", body=body, media_body=media)
    logger.info("Starting resumable upload of %s scheduled at %s",
                video_path, body["status"]["publishAt"])
    response = execute_resumable(
        request,
        on_progress=lambda s: logger.info("Upload progress: %d%%", int(s.progress() * 100)),
    )
    video_id = (response or {}).get("id")
    if not video_id:
        raise RuntimeError(f"Upload finished without a video ID: {response!r}")
    return verify_upload(client, video_id, expected_title=body["snippet"]["title"])


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Upload a human-approved GeetaTalks Short.")
    parser.add_argument("video_path")
    parser.add_argument("title")
    parser.add_argument("description")
    parser.add_argument("publish_at", help="Tz-aware ISO8601, e.g. 2026-12-23T07:00:00+05:30")
    parser.add_argument("--adhyay", required=True, help="Chapter number, integer 1-18")
    parser.add_argument("--shloka", default=None, help="Shloka/verse number for SEO metadata")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate + print request body; no credentials, no upload.")
    args = parser.parse_args(argv)
    try:
        adhyay = validate_adhyay(args.adhyay)
        result = upload_video(args.video_path, args.title, args.description,
                              args.publish_at, adhyay, dry_run=args.dry_run, shloka=args.shloka)
    except ValidationError as exc:
        print(f"VALIDATION FAILED: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # upload/API failures: fail loudly, mark nothing done
        print(f"UPLOAD FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
