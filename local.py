"""Single-process localhost launcher, with precompiled React assets."""
import os
import sys
import shutil
import threading
import webbrowser
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from starlette.responses import PlainTextResponse

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
PORT = 8765
os.environ["BIND"] = "127.0.0.1"
output = Path(os.environ.get('UVD_OUTPUT', Path.home() / 'Downloads' / 'Universal Video Downloader'))
output.mkdir(parents=True, exist_ok=True)
os.environ["DOWNLOAD_PATH"] = str(output.resolve())
if not shutil.which("ffmpeg") and os.name == 'nt':
    import imageio_ffmpeg
    tools = ROOT / "storage" / "bin"
    tools.mkdir(parents=True, exist_ok=True)
    exe = tools / "ffmpeg.exe"
    if not exe.exists():
        shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), exe)
    os.environ["FFMPEG_PATH"] = str(tools)
from main import app
web = ROOT / "web"
if not web.exists():
    web = ROOT.parent / "frontend" / "dist"
app.mount("/", StaticFiles(directory=web, html=True), name="web")
hosts = {"127.0.0.1:8765", "localhost:8765"}
async def local(scope, receive, send):
    if scope["type"] in ("http","websocket"):
        h = dict(scope['headers'])
        host = h.get(b'host',b'').decode('latin1')
        origin = h.get(b'origin')
        if host not in hosts or (origin and origin != ('http://'+host).encode()) or h.get(b'sec-fetch-site') == b'cross-site':
            if scope['type'] == 'websocket':
                return await send({'type':'websocket.close','code':1008})
            return await PlainTextResponse('Local access only', status_code=403)(scope, receive, send)
    await app(scope, receive, send)

if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}/"
    server = uvicorn.Server(uvicorn.Config(local, host="127.0.0.1", port=PORT, access_log=False, proxy_headers=False))
    def open_page():
        import time
        for _ in range(200):
            if server.started:
                webbrowser.open(url)
                return
            time.sleep(0.1)
    if '--no-browser' not in sys.argv:
        threading.Thread(target=open_page, daemon=True).start()
    print("Open", url, "and keep this window open. Press Ctrl+C to stop.", flush=True)
    server.run()
