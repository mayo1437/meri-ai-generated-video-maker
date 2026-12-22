#!/usr/bin/env python3
"""GeetaTalks v4 preflight: one scheduling policy, idempotent state, safe git.

ONE scheduling policy (the only one):
    Publish at the next 07:00 / 13:00 / 19:00 Asia/Kolkata slot that is
    at least 90 minutes ahead AND at least MIN_SPACING_HOURS after every
    already-scheduled publish time. No "+90 minutes from now" uploads,
    no pre-assigned stale slots, no other policy anywhere.

Cooldown: active if the last scheduled publish is anywhere in the future
(the v3 hole let a publish >3h in the future through) or < 4.5h ago.

State (shlokas.json) is migrated in code with defaults; the file itself
is only rewritten on --claim / mark_uploaded, atomically. Each shloka
gains: status (pending|claimed|uploaded|failed), video_id, publish_at,
attempts, script_hash, claimed_at, uploaded_at, last_error.

Git: fetch + fast-forward-only merge of the tracked upstream, refusing
to run on a dirty tree. Never `git pull` (merge/rebase surprises),
never reset. --no-pull skips git entirely; --dry-run does no git, no
network, and writes nothing.

Human approval gate: preflight/claim only reserve a shloka and a slot.
Nothing here uploads; a human must approve the finished film first
(see AUTOPILOT_RULES.md v4).

Usage:
    python3 autopilot_preflight.py [--dry-run] [--json] [--claim]
                                   [--no-pull] [--skip-oauth] [--state PATH]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SLOT_HOURS_IST = (7, 13, 19)
LEAD_MINUTES = 90
MIN_SPACING_HOURS = 4.5
TOKEN_URI = "https://oauth2.googleapis.com/token"
REPO_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_STATE_FILE = os.path.join(REPO_DIR, "shlokas.json")
REQUIRED_ENV = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")


# ---------------------------------------------------------------- time/policy

def parse_dt(value: str | datetime | None) -> datetime | None:
    """Parse an ISO timestamp into a tz-aware datetime.

    Naive timestamps are interpreted as Asia/Kolkata (all GeetaTalks
    scheduling is IST), never silently as UTC.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt


def _as_ist(dt: datetime) -> datetime:
    return parse_dt(dt).astimezone(IST)  # type: ignore[union-attr]


def next_publish_slot(now: datetime | None = None,
                      existing_publish_ats=(),
                      lead_minutes: int = LEAD_MINUTES,
                      min_spacing_hours: float = MIN_SPACING_HOURS) -> datetime:
    """The single GeetaTalks scheduling policy. Returns an IST datetime."""
    now_ist = _as_ist(now or datetime.now(timezone.utc))
    earliest = now_ist + timedelta(minutes=lead_minutes)
    for raw in existing_publish_ats or ():
        other = parse_dt(raw)
        if other is not None:
            earliest = max(earliest, other.astimezone(IST) + timedelta(hours=min_spacing_hours))
    day = earliest.date()
    for _ in range(30):
        for hour in SLOT_HOURS_IST:
            cand = datetime(day.year, day.month, day.day, hour, 0, tzinfo=IST)
            if cand >= earliest:
                return cand
        day += timedelta(days=1)
    raise RuntimeError("No publish slot found within 30 days (should be impossible).")


def is_cooldown_active(last_scheduled_at, now: datetime | None = None) -> tuple[bool, float | None]:
    """Active if last publish is in the future (any distance) or <4.5h ago."""
    last = parse_dt(last_scheduled_at)
    if last is None:
        return False, None
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    hours_since = (now_utc - last.astimezone(timezone.utc)).total_seconds() / 3600.0
    return (hours_since < MIN_SPACING_HOURS), hours_since


# ---------------------------------------------------------------- state

def ensure_state_defaults(data: dict) -> dict:
    """Idempotently add v4 state fields with defaults. Safe to call repeatedly."""
    data.setdefault("styles", ["impasto"])
    data.setdefault("schedule_timezone", "Asia/Kolkata")
    data.setdefault("schedule_slots_ist", ["07:00", "13:00", "19:00"])
    data.setdefault("last_scheduled_at", None)
    for item in data.get("shlokas", []):
        done = bool(item.get("done"))
        item.setdefault("status", "uploaded" if done else "pending")
        if done and item["status"] == "pending":
            item["status"] = "uploaded"
        item.setdefault("video_id", None)
        # Stale pre-assigned slots (Antigravity era: all 701 shlokas carry a
        # scheduled_slot_ist from 2026-12-21) must NEVER be inherited as a
        # publish time. Only claimed/uploaded items keep publish_at; pending
        # items get a fresh slot from next_publish_slot() at claim time.
        if item["status"] in ("claimed", "uploaded") or done:
            item.setdefault("publish_at", item.get("scheduled_slot_ist"))
        else:
            item["publish_at"] = None
        item.setdefault("attempts", 0)
        item.setdefault("script_hash", None)
        item.setdefault("claimed_at", None)
        item.setdefault("uploaded_at", None)
        item.setdefault("last_error", None)
    return data


def script_hash_for(script_text: str) -> str:
    return hashlib.sha256(script_text.strip().encode("utf-8")).hexdigest()


def _existing_publish_ats(data: dict) -> list:
    ats = [data.get("last_scheduled_at")]
    for item in data.get("shlokas", []):
        if item.get("status") in ("claimed", "uploaded") or item.get("done"):
            ats.append(item.get("publish_at") or item.get("scheduled_slot_ist"))
    return [a for a in ats if a]


def claim_next(data: dict, now: datetime | None = None,
               script_text: str | None = None) -> dict | None:
    """Claim the next pending shloka and reserve its publish slot.

    Idempotent: if a shloka is already claimed, that same claim is
    returned unchanged (attempts is not incremented again), so a
    crashed/retried run resumes the same film instead of skipping one.
    """
    ensure_state_defaults(data)
    for item in data.get("shlokas", []):
        if item.get("status") == "claimed":
            return item
    seen_ids = set()
    for item in data.get("shlokas", []):
        # Dedupe guard: never pick done/uploaded/claimed, anything with a
        # video_id already written back, or a duplicate id (repeat cause in
        # the Antigravity era was state not persisting between runs).
        iid = str(item.get("id"))
        if iid in seen_ids:
            continue
        seen_ids.add(iid)
        if item.get("video_id"):
            continue
        if item.get("status") == "pending" and not item.get("done"):
            slot = next_publish_slot(now=now, existing_publish_ats=_existing_publish_ats(data))
            item["status"] = "claimed"
            item["attempts"] = int(item.get("attempts") or 0) + 1
            item["claimed_at"] = _as_ist(now or datetime.now(timezone.utc)).isoformat()
            item["publish_at"] = slot.isoformat()
            item["last_error"] = None
            if script_text is not None:
                item["script_hash"] = script_hash_for(script_text)
            return item
    return None


def _find_item(data: dict, item_id: str) -> dict:
    for item in data.get("shlokas", []):
        if str(item.get("id")) == str(item_id):
            return item
    raise KeyError(f"No shloka with id {item_id!r} in state.")


def mark_uploaded(data: dict, item_id: str, video_id: str, publish_at,
                  now: datetime | None = None) -> dict:
    """Record a completed upload. Idempotent for the same video_id."""
    if not video_id or not str(video_id).strip():
        raise ValueError("video_id is required to mark a shloka uploaded.")
    publish_dt = parse_dt(publish_at)
    if publish_dt is None:
        raise ValueError("publish_at is required to mark a shloka uploaded.")
    ensure_state_defaults(data)
    item = _find_item(data, item_id)
    if item.get("status") == "uploaded" and item.get("video_id") == video_id:
        return item
    item["status"] = "uploaded"
    item["done"] = True
    item["video_id"] = str(video_id)
    item["publish_at"] = publish_dt.astimezone(IST).isoformat()
    item["uploaded_at"] = _as_ist(now or datetime.now(timezone.utc)).isoformat()
    item["last_error"] = None
    data["last_scheduled_at"] = item["publish_at"]
    return item


def mark_failed(data: dict, item_id: str, error: str) -> dict:
    """Release a claim back to pending after a failure (attempts kept)."""
    ensure_state_defaults(data)
    item = _find_item(data, item_id)
    if item.get("status") != "uploaded":
        item["status"] = "pending"
        item["claimed_at"] = None
        item["publish_at"] = None
    item["last_error"] = str(error)[:500]
    return item


def load_state(path: str = DEFAULT_STATE_FILE) -> dict:
    with open(path, encoding="utf-8") as fh:
        return ensure_state_defaults(json.load(fh))


def save_state(data: dict, path: str = DEFAULT_STATE_FILE) -> None:
    """Atomic write: temp file + rename, so a crash never corrupts state."""
    ensure_state_defaults(data)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------- git (safe)

def safe_git_update(repo_dir: str = REPO_DIR, no_pull: bool = False, runner=subprocess.run) -> dict:
    """Fetch + fast-forward-only. Refuses on a dirty tree. Never merges/rebases."""
    if no_pull:
        return {"git": "skipped (--no-pull)"}
    status = runner(["git", "status", "--porcelain"], cwd=repo_dir,
                    capture_output=True, text=True, check=True)
    if status.stdout.strip():
        raise RuntimeError(
            "Working tree is dirty; refusing to update. Commit/stash local "
            "work or re-run with --no-pull."
        )
    runner(["git", "fetch", "origin"], cwd=repo_dir,
           capture_output=True, text=True, check=True)
    runner(["git", "merge", "--ff-only", "@{upstream}"], cwd=repo_dir,
           capture_output=True, text=True, check=True)
    return {"git": "fetched + fast-forwarded to upstream"}


# ---------------------------------------------------------------- checks

def check_oauth(env: dict | None = None, opener=None) -> dict:
    """Verify the refresh token works. Never returns/prints secret values."""
    env = os.environ if env is None else env
    missing = [k for k in REQUIRED_ENV if not str(env.get(k, "")).strip()]
    if missing:
        return {"ok": False, "missing_env": missing,
                "error": f"Missing environment variable(s): {', '.join(missing)}"}
    data = urllib.parse.urlencode({
        "client_id": env["YT_CLIENT_ID"].strip(),
        "client_secret": env["YT_CLIENT_SECRET"].strip(),
        "refresh_token": env["YT_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request(TOKEN_URI, data=data, method="POST")
    open_fn = opener or (lambda r: urllib.request.urlopen(r, timeout=15))
    try:
        with open_fn(req) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            err = json.loads(exc.read().decode("utf-8", errors="replace"))
            reason = err.get("error_description") or err.get("error") or f"HTTP {exc.code}"
        except Exception:
            reason = f"HTTP {exc.code}"
        return {"ok": False, "error": f"YouTube token check failed: {reason}"}
    except (urllib.error.URLError, OSError) as exc:
        return {"ok": False, "error": f"YouTube token check failed: network error ({exc})"}
    if not body.get("access_token"):
        return {"ok": False, "error": "YouTube token check failed: no access_token returned."}
    return {"ok": True}


def _node_major() -> int | None:
    exe = shutil.which("node")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    m = re.search(r"v(\d+)\.", out.stdout)
    return int(m.group(1)) if m else None


def _has_noto_serif_devanagari() -> bool:
    exe = shutil.which("fc-list")
    if not exe:
        return False
    try:
        out = subprocess.run([exe], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return "noto serif devanagari" in out.stdout.lower()


def check_dependencies() -> dict:
    checks: dict[str, dict] = {}
    for binary in ("ffmpeg", "ffprobe"):
        path = shutil.which(binary)
        checks[binary] = {"ok": bool(path), "detail": path or "not on PATH"}
    major = _node_major()
    checks["node>=20"] = {"ok": bool(major and major >= 20),
                          "detail": f"node v{major}" if major else "node not found"}
    for mod in ("edge_tts", "google.auth", "googleapiclient"):
        try:
            importlib.import_module(mod)
            checks[mod] = {"ok": True, "detail": "importable"}
        except ImportError:
            checks[mod] = {"ok": False, "detail": "not installed (run ./setup.sh)"}
    font_ok = _has_noto_serif_devanagari()
    checks["Noto Serif Devanagari"] = {
        "ok": font_ok,
        "detail": "found via fc-list" if font_ok else "not found via fc-list",
    }
    missing = [name for name, c in checks.items() if not c["ok"]]
    return {"ok": not missing, "missing": missing, "checks": checks}


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GeetaTalks v4 preflight.")
    parser.add_argument("--dry-run", action="store_true",
                        help="No git, no network, no state writes; report only.")
    parser.add_argument("--json", action="store_true", help="Machine-readable output.")
    parser.add_argument("--claim", action="store_true",
                        help="Claim the next pending shloka and persist state "
                             "(preview only when combined with --dry-run).")
    parser.add_argument("--no-pull", action="store_true", help="Skip the safe git update.")
    parser.add_argument("--skip-oauth", action="store_true", help="Skip the OAuth refresh check.")
    parser.add_argument("--state", default=DEFAULT_STATE_FILE, help="Path to shlokas.json.")
    args = parser.parse_args(argv)

    def emit(payload: dict, human: str) -> None:
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else human)

    try:
        git_result = {"git": "skipped (--dry-run)"} if args.dry_run else \
            safe_git_update(no_pull=args.no_pull)
        data = load_state(args.state)
    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"PREFLIGHT FAILED: {exc}", file=sys.stderr)
        return 1

    active, hours_since = is_cooldown_active(data.get("last_scheduled_at"))
    remaining = [s for s in data.get("shlokas", [])
                 if s.get("status") in ("pending", "claimed") and not s.get("done")]
    slot = next_publish_slot(existing_publish_ats=_existing_publish_ats(data))

    report = {
        "status": "COOLDOWN" if active else "PREFLIGHT_OK",
        "dry_run": args.dry_run,
        "git": git_result["git"],
        "cooldown_active": active,
        "hours_since_last_scheduled": None if hours_since is None else round(hours_since, 2),
        "last_scheduled_at": data.get("last_scheduled_at"),
        "recommended_publish_at": slot.isoformat(),
        "remaining_count": len(remaining),
        "human_approval_required_before_upload": True,
    }

    if active and not args.dry_run:
        emit(report, "Skipping — cooldown active.")
        return 0
    if not remaining:
        emit({**report, "status": "NO_PENDING_SHLOKAS"},
             "NO_PENDING_SHLOKAS: all shlokas are uploaded.")
        return 4

    if not args.dry_run and not args.skip_oauth:
        oauth = check_oauth()
        report["oauth"] = oauth
        if not oauth["ok"]:
            print(f"PREFLIGHT FAILED: {oauth['error']}", file=sys.stderr)
            return 2
    deps = check_dependencies()
    report["dependencies"] = deps
    if not deps["ok"] and not args.dry_run:
        print(f"PREFLIGHT FAILED: missing {', '.join(deps['missing'])}. Run ./setup.sh.",
              file=sys.stderr)
        return 3

    claimed = None
    if args.claim:
        claimed = claim_next(data)
        if claimed is not None and not args.dry_run:
            save_state(data, args.state)
    nxt = claimed or remaining[0]
    chapter = nxt.get("chapter")
    report.update({
        "claimed": bool(claimed),
        "next_shloka": nxt,
        "adhyay_label": f"Geeta Adhyay {chapter}",
        "adhyay_hashtags": (
            f"#GeetaAdhyay #GeetaAdhyay{chapter} #BhagavadGita #ShriKrishna "
            "#GeetaTalks #Shorts #Spirituality #HindiMotivation"
        ),
    })
    emit(report,
         f"PREFLIGHT_OK next={nxt.get('id')} publish_at={slot.isoformat()} "
         f"remaining={len(remaining)} claimed={bool(claimed)} "
         f"(human approval required before any upload)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
