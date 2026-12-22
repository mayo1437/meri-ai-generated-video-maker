#!/usr/bin/env python3
"""GeetaTalks Autopilot preflight check.

Performs, in order:
1. Pull latest `main` from origin (unless --no-pull is passed).
2. Enforce cooldown from `shlokas.json` (`last_scheduled_at`):
   skip immediately if last scheduled time is < 4.5 hours ago
   OR still <= 3.0 hours in the future.
3. Verify YT_CLIENT_ID, YT_CLIENT_SECRET, and YT_REFRESH_TOKEN by performing
   a live OAuth refresh against https://oauth2.googleapis.com/token (never
   prints secret values). Fails loudly on DNS/network or auth errors.
4. Verify required tools/packages (`ffmpeg`, `ffprobe`, `edge-tts`,
   `google-auth`, `google-api-python-client`).
5. Report the next pending shloka (`done: false`), style, and remaining count.

Usage:
    python3 autopilot_preflight.py [--no-pull] [--skip-cooldown]
"""

import argparse
from datetime import datetime, timezone
import importlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URI = "https://oauth2.googleapis.com/token"
COOLDOWN_PAST_HOURS = 4.5
COOLDOWN_FUTURE_HOURS = 3.0
SHLOKAS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shlokas.json")


def pull_latest() -> None:
    repo_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        subprocess.run(
            ["git", "pull", "origin", "main"],
            cwd=repo_dir,
            check=True,
            text=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError as exc:
        print(f"PREFLIGHT FAILED: git pull origin main failed: {exc.stderr.strip()}", file=sys.stderr)
        sys.exit(1)


def is_cooldown_active(last_scheduled_at: str | None, now_utc: datetime | None = None) -> tuple[bool, float | None]:
    """Return (active, hours_since_last_scheduled)."""
    if not last_scheduled_at:
        return False, None
    parsed = datetime.fromisoformat(last_scheduled_at.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    now = now_utc or datetime.now(timezone.utc)
    hours_since = (now - parsed.astimezone(timezone.utc)).total_seconds() / 3600.0
    # Active if less than 4.5 hours ago (0 <= hours_since < 4.5)
    # OR still within 3 hours in the future (-3.0 <= hours_since < 0).
    active = (-COOLDOWN_FUTURE_HOURS <= hours_since < COOLDOWN_PAST_HOURS)
    return active, hours_since


def check_oauth_refresh() -> None:
    required = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    missing = [k for k in required if not os.environ.get(k, "").strip()]
    if missing:
        print(
            f"YOUTUBE TOKEN CHECK FAILED: Missing environment variable(s): {', '.join(missing)}.",
            file=sys.stderr,
        )
        sys.exit(2)

    data = urllib.parse.urlencode(
        {
            "client_id": os.environ["YT_CLIENT_ID"].strip(),
            "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
            "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(),
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")

    req = urllib.request.Request(TOKEN_URI, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if not body.get("access_token"):
                print(
                    "YOUTUBE TOKEN CHECK FAILED: No access_token returned. Re-authorize and update YT_REFRESH_TOKEN.",
                    file=sys.stderr,
                )
                sys.exit(2)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            err = json.loads(raw)
            reason = err.get("error_description") or err.get("error") or f"HTTP {exc.code}"
        except Exception:
            reason = f"HTTP {exc.code}"
        print(
            f"YOUTUBE TOKEN CHECK FAILED: {reason}. Re-authorize and update YT_REFRESH_TOKEN.",
            file=sys.stderr,
        )
        sys.exit(2)
    except urllib.error.URLError as exc:
        print(
            f"YOUTUBE TOKEN CHECK FAILED: Network/DNS error contacting oauth2.googleapis.com ({exc.reason}).",
            file=sys.stderr,
        )
        sys.exit(2)
    except Exception as exc:
        print(
            f"YOUTUBE TOKEN CHECK FAILED: Unexpected error ({type(exc).__name__}: {exc}).",
            file=sys.stderr,
        )
        sys.exit(2)


def check_dependencies() -> None:
    missing = []
    for binary in ("ffmpeg", "ffprobe"):
        if not shutil.which(binary):
            missing.append(binary)
    for mod in ("edge_tts", "google.auth", "googleapiclient"):
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        print(
            f"PREFLIGHT FAILED: Missing required dependencies: {', '.join(missing)}. Run ./setup.sh first.",
            file=sys.stderr,
        )
        sys.exit(3)


def get_next_slot_ist(data: dict, now_utc: datetime | None = None) -> str:
    """Return the next upcoming IST slot from schedule_slots_ist (07:00, 13:00, 19:00)."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo

    ist = ZoneInfo(data.get("schedule_timezone") or "Asia/Kolkata")
    slots = data.get("schedule_slots_ist") or ["07:00", "13:00", "19:00"]
    now_ist = (now_utc or datetime.now(timezone.utc)).astimezone(ist)
    # Require at least 15 minutes lead time for YouTube scheduling
    min_dt = now_ist + timedelta(minutes=15)

    last_sched = data.get("last_scheduled_at")
    if last_sched:
        parsed = datetime.fromisoformat(last_sched.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        after_last = parsed.astimezone(ist) + timedelta(minutes=1)
        if after_last > min_dt:
            min_dt = after_last

    day = min_dt.date()
    for _ in range(7):
        for slot in slots:
            hh, mm = map(int, slot.split(":"))
            cand = datetime(day.year, day.month, day.day, hh, mm, 0, tzinfo=ist)
            if cand >= min_dt:
                return cand.strftime("%Y-%m-%dT%H:%M:00+05:30")
        day += timedelta(days=1)
    return min_dt.strftime("%Y-%m-%dT%H:%M:00+05:30")


def main() -> None:
    parser = argparse.ArgumentParser(description="GeetaTalks Autopilot preflight checker.")
    parser.add_argument("--no-pull", action="store_true", help="Skip git pull origin main.")
    parser.add_argument("--skip-cooldown", action="store_true", help="Bypass cooldown check (manual runs only).")
    args = parser.parse_args()

    if not args.no_pull:
        pull_latest()

    if not os.path.isfile(SHLOKAS_FILE):
        print(f"PREFLIGHT FAILED: {SHLOKAS_FILE} not found.", file=sys.stderr)
        sys.exit(1)

    with open(SHLOKAS_FILE, encoding="utf-8") as f:
        data = json.load(f)

    if not args.skip_cooldown:
        active, hours_since = is_cooldown_active(data.get("last_scheduled_at"))
        if active:
            print("Skipping — cooldown active.")
            sys.exit(0)

    check_oauth_refresh()
    check_dependencies()

    remaining = [s for s in data.get("shlokas", []) if not s.get("done")]
    if not remaining:
        print("NO_PENDING_SHLOKAS: All shlokas are marked done. Add more entries to shlokas.json.", file=sys.stderr)
        sys.exit(4)

    styles = data.get("styles") or ["impasto"]
    style = styles[0]
    if styles != ["impasto"]:
        print(f"WARNING: Expected locked styles ['impasto'], found {styles}.", file=sys.stderr)

    recommended_slot = get_next_slot_ist(data)
    next_item = remaining[0]
    if next_item.get("scheduled_slot_ist"):
        # Use pre-assigned slot only if it's still in the future (+15m)
        assigned_dt = datetime.fromisoformat(next_item["scheduled_slot_ist"].replace("Z", "+00:00"))
        if assigned_dt.astimezone(timezone.utc) >= datetime.now(timezone.utc):
            recommended_slot = next_item["scheduled_slot_ist"]

    chapter = next_item["chapter"]
    print(
        json.dumps(
            {
                "status": "PREFLIGHT_OK",
                "style": style,
                "remaining_count": len(remaining),
                "schedule_slots_ist": data.get("schedule_slots_ist") or ["07:00", "13:00", "19:00"],
                "recommended_publish_at": recommended_slot,
                "adhyay_label": f"Geeta Adhyay {chapter}",
                "adhyay_hashtags": (
                    f"#GeetaAdhyay #GeetaAdhyay{chapter} "
                    "#BhagavadGita #ShriKrishna #GeetaTalks #Shorts #Spirituality #HindiMotivation"
                ),
                "next_shloka": next_item,
                "last_scheduled_at": data.get("last_scheduled_at"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
