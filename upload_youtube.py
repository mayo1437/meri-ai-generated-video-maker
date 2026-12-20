#!/usr/bin/env python3
"""Upload and schedule a YouTube Short for the GeetaTalks channel.

Usage:
    python3 upload_youtube.py <video_path> <title> <description> <publish_at_iso8601>

Required environment variables:
    YT_CLIENT_ID      - Google OAuth 2.0 client ID
    YT_CLIENT_SECRET  - Google OAuth 2.0 client secret
    YT_REFRESH_TOKEN  - OAuth 2.0 refresh token with youtube.upload scope
"""

import logging
import os
import sys

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("upload_youtube")

TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TAGS = ["BhagavadGita", "GeetaTalks", "Shorts", "Gita", "Spirituality"]
CATEGORY_ID = "22"  # People & Blogs
CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB resumable upload chunks


def get_required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        logger.error("Missing required environment variable: %s", name)
        sys.exit(1)
    return value


def build_youtube_client():
    client_id = get_required_env("YT_CLIENT_ID")
    client_secret = get_required_env("YT_CLIENT_SECRET")
    refresh_token = get_required_env("YT_REFRESH_TOKEN")

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    try:
        credentials.refresh(Request())
    except RefreshError as exc:
        logger.error("Failed to refresh YouTube OAuth token: %s", exc)
        sys.exit(1)

    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def upload_video(video_path: str, title: str, description: str, publish_at: str) -> str:
    if not os.path.isfile(video_path):
        logger.error("Video file not found: %s", video_path)
        sys.exit(1)

    youtube = build_youtube_client()

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": TAGS,
            "categoryId": CATEGORY_ID,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        video_path,
        mimetype="video/*",
        chunksize=CHUNK_SIZE,
        resumable=True,
    )

    logger.info("Starting resumable upload for %s (scheduled at %s)", video_path, publish_at)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    try:
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info("Upload progress: %d%%", int(status.progress() * 100))
    except HttpError as exc:
        logger.error(
            "YouTube API HTTP error (%s): %s",
            exc.resp.status,
            exc.content.decode("utf-8", errors="replace"),
        )
        sys.exit(1)
    except Exception as exc:
        logger.error("Unexpected error during upload: %s", exc)
        sys.exit(1)

    video_id = response.get("id")
    if not video_id:
        logger.error("Upload finished without returning a video ID. Response: %s", response)
        sys.exit(1)

    video_url = f"https://www.youtube.com/shorts/{video_id}"
    logger.info("Upload complete! Video ID: %s (%s)", video_id, video_url)
    return video_id


def main() -> None:
    if len(sys.argv) != 5:
        print(
            "Usage: python3 upload_youtube.py <video_path> <title> <description> <publish_at_iso8601>",
            file=sys.stderr,
        )
        sys.exit(2)

    video_path, title, description, publish_at = sys.argv[1:5]
    upload_video(video_path, title, description, publish_at)


if __name__ == "__main__":
    main()
