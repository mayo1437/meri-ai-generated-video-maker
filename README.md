# GeetaTalks

Automated YouTube Shorts pipeline for **GeetaTalks**, publishing two vertical Bhagavad Gita Shorts every day (**7:00 AM IST** and **7:00 PM IST**), rendered in code with [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar.git).

## Repository Structure

| File | Purpose |
| --- | --- |
| `shlokas.json` | Rotation state (`last_style_index`), 12 Lemo-Opuscar style folder slugs, and 14 iconic Bhagavad Gita shlokas in Devanagari Sanskrit with completion flags (`done`). |
| `upload_youtube.py` | CLI tool to upload a rendered video via resumable `youtube.videos().insert` as `private` and schedule its `publishAt` time. |
| `setup.sh` | Verifies `node`, `ffmpeg`, and `python3`, installs `google-auth` and `google-api-python-client`, and clones Lemo-Opuscar (`--depth 1`) into `$HOME/lemo-opuscar`. |
| `PRIVACY.md` | Privacy policy for the GeetaTalks Google OAuth app (single-owner automation, no third-party data collected). |

*(This repository is based on a fork of `lemomo-ai/lemo-opuscar`, so all Lemo-Opuscar `styles/`, `core/`, and `tools/` directories remain available.)*

## Daily Cloud Workflow (2:00 AM IST)

1. Run `./setup.sh` to verify tools and install upload dependencies.
2. Read the next two shlokas from `shlokas.json` where `"done": false`, advancing `"last_style_index"` modulo the length of `"styles"` for each Short.
3. Render both Shorts at **1080×1920** (vertical 9:16) using the selected Lemo-Opuscar styles.
4. Schedule both uploads using `upload_youtube.py`:
   - Morning Short: **07:00 IST** (`+05:30`, i.e., `01:30:00Z` UTC)
   - Evening Short: **19:00 IST** (`+05:30`, i.e., `13:30:00Z` UTC)
5. Mark the uploaded shlokas `"done": true` and commit the updated `shlokas.json`.

### Upload CLI Usage

```bash
python3 upload_youtube.py <video_path> <title> <description> <publish_at_iso8601>
```

Example:

```bash
python3 upload_youtube.py output/short_2_47.mp4 "Karma Yoga | Gita 2.47 #Shorts" "Bhagavad Gita Chapter 2, Verse 47" "2026-12-21T01:30:00Z"
```

## Required Environment Secrets

| Secret | Description |
| --- | --- |
| `YT_CLIENT_ID` | Google Cloud OAuth 2.0 Client ID |
| `YT_CLIENT_SECRET` | Google Cloud OAuth 2.0 Client Secret |
| `YT_REFRESH_TOKEN` | OAuth 2.0 Refresh Token authorized with the `youtube.upload` scope |

## Privacy Policy

See [`PRIVACY.md`](PRIVACY.md).
