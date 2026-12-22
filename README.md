---
title: Universal Video Downloader
emoji: 🎬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Universal Video Downloader

FastAPI + React (`yt-dlp` + `ffmpeg`) web application, configured for Docker deployment (Hugging Face Spaces / Render).

### PDFWITHLOVE streaming integration

The Docker entrypoint also exposes a separate API for the production PDFWITHLOVE origin. POST a supported public post URL to `/pwl/extract` as JSON with the field `url`. The response contains title, duration, an optional thumbnail reference, and individual audio/video tracks. POST one returned `token` to `/pwl/stream` as JSON to stream the selected bytes. GET `/pwl/health` for deployment checks.

These routes omit the desktop queue, history, cookies and server filesystem. Tokens are signed, expire after 15 minutes or a restart, and belong to one service process. Keep them in memory only. The API validates source domains and media hosts, rejects restricted items and accepts only compatible HTTPS tracks. Use with content you have permission to save. Website origin checks are not authentication. Monitor request volume and outbound traffic on the hosting plan. Existing desktop endpoints are independent of this flow.

Run `python -B test_pwl.py` for offline integration checks with the project dependencies installed.
