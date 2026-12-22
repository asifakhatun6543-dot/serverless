"""Offline contract checks with FastAPI, stubbed upstream and real stream handling."""

from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import pwl
from server import app

post = "https://youtu.be/abcdefghijk"
headers = {"Origin": pwl.SITE}
for bad in [
    "https://169.254.169.254/",
    "https://youtube.com.evil/watch?v=abcdefghijk",
    "http://youtu.be/abcdefghijk",
    "https://x@youtu.be/abcdefghijk",
    "https://youtu.be:443/abcdefghijk",
]:
    try:
        pwl.public_link(bad)
    except ValueError:
        continue
    raise AssertionError(bad)
assert (
    pwl.public_link(post + "?si=abc") == "https://www.youtube.com/watch?v=abcdefghijk"
)
for bad in [
    {"age_limit": 18},
    {"availability": "private"},
    {"has_drm": True},
    {"is_live": True},
]:
    assert pwl.restricted(bad)
assert not pwl.media_url("https://googlevideo.com.evil.com/file")
assert not pwl.media_url("https://googlevideo.com@localhost/file")
info = {
    "title": "Demo",
    "thumbnail": "https://i.ytimg.com/image.jpg",
    "formats": [
        {
            "ext": "mp4",
            "protocol": "https",
            "height": 1080,
            "acodec": "none",
            "url": "https://media.googlevideo.com/video",
        },
        {
            "ext": "m4a",
            "protocol": "https",
            "vcodec": "none",
            "abr": 128,
            "url": "https://media.googlevideo.com/audio",
        },
        {"ext": "mp4", "protocol": "https", "url": "https://other.example/file"},
        {
            "ext": "mp4",
            "protocol": "https",
            "has_drm": True,
            "url": "https://media.googlevideo.com/private",
        },
    ],
}
client = TestClient(app)
url = "/pwl/extract"
assert client.get("/pwl/health").json()["mode"] == "stream"
assert client.get("/health").status_code == 200
assert client.get("/").status_code == 200
assert client.post(url, json={"url": post}).status_code == 403
preflight = {
    **headers,
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type",
}
assert (
    client.options(url, headers=preflight).headers["access-control-allow-origin"]
    == pwl.SITE
)
assert client.options("/api/download", headers=preflight).status_code == 400
assert (
    client.post(url, headers=headers, json={"url": post, "cookies": "x"}).status_code
    == 400
)
with patch.object(pwl.yt_dlp.YoutubeDL, "extract_info", return_value=info) as extract:
    r = client.post(url, json={"url": post}, headers=headers)
    assert r.status_code == 200, r.text
    extract.assert_called_once_with(pwl.public_link(post), download=False)
    data = r.json()
    assert [f["kind"] for f in data["formats"]] == ["video", "audio"]
    assert pwl.unpack(data["thumbnail"])[0] == "image"
    assert r.headers["cache-control"] == "private, no-store"
token = data["formats"][0]["token"]


def call(t):
    return client.post("/pwl/stream", headers=headers, json={"token": t})


assert call("Xx" + token[3:]).status_code == 410
with patch.object(pwl.time, "time", return_value=9999999999):
    assert call(token).status_code == 410


async def body():
    yield b"media" * 24000


def mock(request):
    assert request.url.host == "media.googlevideo.com"
    return httpx.Response(200, headers={"content-type": "video/mp4"}, content=body())


real = httpx.AsyncClient
with patch.object(
    pwl.httpx,
    "AsyncClient",
    lambda **kw: real(transport=httpx.MockTransport(mock), **kw),
):
    for i in range(8):
        response = call(token)
        assert (
            response.content == b"media" * 24000
            and response.headers["cache-control"] == "private, no-store"
        )
print(
    "PASS CORS isolation, desktop UI, extract, tickets, restricted sources, stream + cleanup"
)

with (
    patch.object(pwl.yt_dlp.YoutubeDL, "extract_info", side_effect=ValueError()),
    patch.object(
        pwl.httpx,
        "get",
        return_value=httpx.Response(
            200,
            request=httpx.Request("GET", "https://www.youtube.com/oembed"),
            json={"title": "Test", "thumbnail_url": "https://i.ytimg.com/cover.jpg"},
        ),
    ),
):
    data = client.post(url, json={"url": post}, headers=headers).json()
    assert (
        data["notice"] == "preview_only" and data["formats"] == [] and data["thumbnail"]
    )
