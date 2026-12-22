"""Separate streaming routes for PDFWITHLOVE. No job queue, database, file or cookie input."""

import asyncio
import base64
import hmac
import json
import re
import secrets
import time
from collections import deque
from contextlib import AsyncExitStack
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
import yt_dlp
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse, StreamingResponse

SITE = "https://pdfwithlove.in"
api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
api.add_middleware(
    CORSMiddleware,
    allow_origins=[SITE],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)
secret = secrets.token_bytes(32)
jobs = asyncio.Semaphore(2)
streams = asyncio.Semaphore(6)
requests = deque()
headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


class VideoRoutes:
    """Route before the desktop app's localhost-only CORS middleware."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        target = (
            api
            if scope["type"] == "http" and scope["path"].startswith("/pwl/")
            else self.app
        )
        await target(scope, receive, send)


def public_link(raw):
    if not isinstance(raw, str) or len(raw) > 2048:
        raise ValueError()
    u = urlsplit(raw)
    if u.scheme != "https" or not u.hostname or u.hostname != u.netloc.lower():
        raise ValueError()
    host = u.hostname.removeprefix("www.").removeprefix("m.").removeprefix("music.")
    path = u.path.strip("/")
    query = parse_qs(u.query)
    if host in ("youtube.com", "youtu.be", "youtube-nocookie.com"):
        if host == "youtu.be":
            key = path
        elif path == "watch":
            key = query.get("v", [""])[0]
        elif path.startswith(("shorts/", "embed/", "live/")) and path.count("/") == 1:
            key = path.split("/")[-1]
        else:
            raise ValueError()
        if re.fullmatch(r"[\w-]{11}", key, re.ASCII):
            return "https://www.youtube.com/watch?v=" + key
    if host == "instagram.com":
        post = re.fullmatch(r"(?:[\w.]+/)?(reels?|p|tv)/([\w-]+)", path, re.ASCII)
        if post:
            return f"https://www.instagram.com/{post[1].removesuffix('s')}/{post[2]}/"
    if host in ("facebook.com", "fb.com"):
        if re.fullmatch(r"(reel|[a-zA-Z0-9_][\w.]*/videos)/[0-9]+", path, re.ASCII):
            return "https://www.facebook.com/" + path
        if path == "watch" and re.fullmatch(r"[0-9]+", query.get("v", [""])[0]):
            return "https://www.facebook.com/watch/?v=" + query["v"][0]
    if host == "commons.wikimedia.org" and re.fullmatch(
        r"wiki/File:[a-zA-Z0-9_.,()%~-]+\.(?:webm|mp4)", path
    ):
        return "https://commons.wikimedia.org/" + path
    if host == "vimeo.com" and re.fullmatch("[0-9]+", path):
        return "https://vimeo.com/" + path
    if host == "tiktok.com" and re.fullmatch(r"@[\w.]+/video/[0-9]+", path, re.ASCII):
        return "https://www.tiktok.com/" + path
    if host in ("twitter.com", "x.com") and re.fullmatch(
        r"\w+/status/[0-9]+", path, re.ASCII
    ):
        return "https://x.com/" + path
    raise ValueError()


CDNS = (
    "upload.wikimedia.org",
    "thumb.wikimedia.org",
    "googlevideo.com",
    "ytimg.com",
    "cdninstagram.com",
    "fbcdn.net",
    "vimeocdn.com",
    "tiktokcdn.com",
    "tiktokcdn-us.com",
    "tiktokv.com",
    "twimg.com",
    "tiktokcdn-eu.com",
)


def media_url(raw):
    if not isinstance(raw, str) or len(raw) > 12000:
        return False
    u = urlsplit(raw)
    return (
        u.scheme == "https"
        and u.hostname
        and u.netloc.lower() == u.hostname
        and re.fullmatch(r"[a-z0-9.-]+", u.hostname)
        and any(u.hostname == d or u.hostname.endswith("." + d) for d in CDNS)
    )


def ticket(url, kind):
    # Short-lived stateless reference. No source credentials or local paths.
    body = json.dumps(
        [int(time.time()) + 900, kind, url], separators=(",", ":")
    ).encode()
    return base64.urlsafe_b64encode(hmac.digest(secret, body, "sha256") + body).decode()


def unpack(token):
    if not isinstance(token, str) or len(token) > 24000:
        raise ValueError()
    raw = base64.b64decode(token, altchars=b"-_", validate=True)
    if not hmac.compare_digest(raw[:32], hmac.digest(secret, raw[32:], "sha256")):
        raise ValueError()
    expires, kind, url = json.loads(raw[32:])
    if time.time() >= expires or not media_url(url):
        raise ValueError()
    return kind, url


def restricted(info, *, incomplete=False):
    if (
        (info.get("age_limit") or 0) > 0
        or info.get("availability") not in (None, "public")
        or info.get("is_live")
        or info.get("live_status") in ("is_live", "is_upcoming")
        or info.get("has_drm")
        or info.get("_type") in ("playlist", "multi_video")
    ):
        return "Only unrestricted public media."


def describe(info):
    if not info or restricted(info) or info.get("entries"):
        raise ValueError()
    formats = []
    for f in info.get("formats") or [info]:
        if (
            f.get("has_drm")
            or f.get("protocol") != "https"
            or not media_url(f.get("url"))
            or f.get("fragments")
            or f.get("ext") not in ("mp4", "m4a", "webm", "mp3", "opus")
        ):
            continue
        video = f.get("vcodec") != "none" and f["ext"] in ("mp4", "webm")
        audio = f.get("acodec") != "none"
        if not video and not audio:
            continue
        kind = "both" if video and audio else "video" if video else "audio"
        formats.append(
            {
                "kind": kind,
                "ext": f["ext"],
                "height": f.get("height"),
                "width": f.get("width"),
                "fps": f.get("fps"),
                "bitrate": f.get("abr") if not video else f.get("tbr"),
                "size": f.get("filesize"),
                "codec": f.get("vcodec") if video else f.get("acodec"),
                "token": ticket(f["url"], kind),
            }
        )
    if not formats:
        raise ValueError()
    image = info.get("thumbnail")
    return {
        "title": str(info.get("title") or "Video")[:200],
        "duration": info.get("duration"),
        "thumbnail": ticket(image, "image") if media_url(image) else None,
        "formats": formats[-100:],
    }


class Quiet:
    def debug(self, *args, **kwargs):
        pass

    info = warning = error = debug


def commons_preview(url):
    try:
        response = httpx.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "titles": unquote(urlsplit(url).path.split("/wiki/")[-1]),
                "action": "query",
                "format": "json",
                "prop": "videoinfo",
                "viprop": "url",
                "viurlwidth": 640,
            },
            headers={
                "User-Agent": "PDFWITHLOVE/1.0 (https://pdfwithlove.in/contact-us/)"
            },
            timeout=6,
        )
        response.raise_for_status()
        pages = response.json()["query"]["pages"]
        preview = next(iter(pages.values()))["videoinfo"][0]["thumburl"]
        if media_url(preview):
            return ticket(preview, "image")
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        StopIteration,
        httpx.HTTPError,
    ):
        return None
    return None


def extract(url):
    opts = {
        "quiet": True,
        "logger": Quiet(),
        "no_warnings": True,
        "cachedir": False,
        "skip_download": True,
        "match_filter": restricted,
        "age_limit": 0,
        "noplaylist": True,
        "playlistend": 1,
        "ignoreconfig": True,
        "allowed_extractors": [
            "wikimedia.org",
            "youtube",
            "instagram",
            "facebook",
            "facebook:reel",
            "tiktok",
            "twitter",
            "vimeo",
        ],
        "socket_timeout": 12,
        "extractor_retries": 1,
        "retries": 1,
        "js_runtimes": {"node": {}},
        "proxy": "",
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            details = describe(ydl.extract_info(url, download=False))
            if (
                not details["thumbnail"]
                and urlsplit(url).hostname == "commons.wikimedia.org"
            ):
                details["thumbnail"] = commons_preview(url)
            return details
    except (ValueError, yt_dlp.utils.DownloadError):
        # A public preview does not imply permission or ability to download.
        endpoint = {
            "www.youtube.com": "https://www.youtube.com/oembed",
            "vimeo.com": "https://vimeo.com/api/oembed.json",
        }.get(urlsplit(url).hostname)
        if not endpoint:
            raise
        response = httpx.get(endpoint, params={"url": url, "format": "json"}, timeout=8)
        response.raise_for_status()
        data = response.json()
        image = data.get("thumbnail_url")
        if not data.get("title"):
            raise ValueError()
        return {
            "title": str(data["title"])[:200],
            "duration": data.get("duration"),
            "thumbnail": ticket(image, "image") if media_url(image) else None,
            "formats": [],
            "notice": "preview_only",
        }


def error(code, status):
    return JSONResponse({"error": code}, status_code=status, headers=headers)


async def payload(request, field):
    if (
        request.headers.get("content-type", "").split(";")[0] != "application/json"
        or not 0 < int(request.headers.get("content-length", "0")) < 26000
    ):
        raise ValueError()
    data = await request.json()
    if not isinstance(data, dict) or set(data) != {field}:
        raise ValueError()
    return data[field]


@api.get("/pwl/health")
async def health():
    return {"status": "ok", "version": 3, "mode": "stream"}


@api.post("/pwl/extract")
async def metadata(request: Request):
    if request.headers.get("origin") != SITE:
        return error("origin", 403)
    try:
        url = public_link(await payload(request, "url"))
    except (TypeError, ValueError, RecursionError):
        return error("url", 400)
    now = time.monotonic()
    while requests and now - requests[0] > 60:
        requests.popleft()
    if jobs.locked() or len(requests) >= 24:
        return error("busy", 429)
    requests.append(now)
    await jobs.acquire()
    future = asyncio.get_running_loop().run_in_executor(None, extract, url)
    future.add_done_callback(lambda _: jobs.release())
    try:
        return JSONResponse(
            await asyncio.wait_for(asyncio.shield(future), 65), headers=headers
        )
    except TimeoutError:
        return error("timeout", 504)
    except Exception:  # noqa: BLE001 - never expose source URLs in errors
        return error("unavailable", 422)


@api.post("/pwl/stream")
async def relay(request: Request):
    if request.headers.get("origin") != SITE:
        return error("origin", 403)
    try:
        kind, url = unpack(await payload(request, "token"))
    except (TypeError, ValueError, RecursionError):
        return error("expired", 410)
    if streams.locked():
        return error("busy", 429)
    stack = AsyncExitStack()
    handed_off = False
    try:
        await stack.enter_async_context(streams)
        client = await stack.enter_async_context(
            httpx.AsyncClient(timeout=25, trust_env=False)
        )
        source = await stack.enter_async_context(
            client.stream(
                "GET",
                url,
                headers={
                    "Accept-Encoding": "identity",
                    "User-Agent": "PDFWITHLOVE/1.0 (https://pdfwithlove.in/contact-us/)",
                },
            )
        )
        mime = source.headers.get("content-type", "").split(";")[0].lower()
        allowed = (
            mime in {"image/jpeg", "image/webp", "image/png", "image/avif"}
            if kind == "image"
            else mime.startswith(("video/", "audio/"))
            or mime == "application/octet-stream"
        )
        if (
            source.status_code != 200
            or not allowed
            or source.headers.get("content-encoding", "identity") != "identity"
        ):
            return error("unavailable", 422)
        extra = dict(headers)
        size = source.headers.get("content-length", "")
        if size.isdigit():
            extra["Content-Length"] = size
        response = Transfer(source.aiter_raw(65536), media_type=mime, headers=extra)
        response.stack = stack
        handed_off = True
        return response
    except httpx.HTTPError:
        return error("upstream", 502)
    finally:
        if not handed_off:
            await stack.aclose()


class Transfer(StreamingResponse):
    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.stack.aclose()
