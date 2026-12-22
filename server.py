"""Cloud/Docker entrypoint serving both FastAPI backend and precompiled React UI."""
import os
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

storage_dir = ROOT / "storage"
downloads_dir = Path(os.environ.get("DOWNLOAD_PATH", str(storage_dir / "downloads")))
downloads_dir.mkdir(parents=True, exist_ok=True)
os.environ["DOWNLOAD_PATH"] = str(downloads_dir.resolve())

db_path = Path(os.environ.get("DB_PATH", str(storage_dir / "downloader.db")))
db_path.parent.mkdir(parents=True, exist_ok=True)
os.environ["DB_PATH"] = str(db_path.resolve())

port = int(os.environ.get("PORT", "7860"))
os.environ.setdefault("BIND", "0.0.0.0")

from main import app  # noqa: E402
from pwl import VideoRoutes

app.add_middleware(VideoRoutes)

web_dir = ROOT / "web"
if web_dir.exists():
    app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("BIND", "0.0.0.0"),
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )
