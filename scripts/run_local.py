"""Run the built React workspace and API on one loopback port."""

import shutil
import subprocess

import uvicorn
from fastapi.staticfiles import StaticFiles

from backend.app.config import PERSON_MODEL, POSE_MODEL, PROJECT_ROOT


def main():
    dist = PROJECT_ROOT / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit("Build the interface first with (cd frontend && npm ci && npm run build)")
    for model in (PERSON_MODEL, POSE_MODEL):
        if not model.is_file() or model.stat().st_size < 1024:
            raise SystemExit(f"Missing or incomplete model file: {model.name}")
    if not all(shutil.which(cmd) for cmd in ("ffmpeg", "ffprobe")):
        raise SystemExit("Install FFmpeg including ffprobe before starting.")
    encoders = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True
    )
    if encoders.returncode or "libx264" not in encoders.stdout.split():
        raise SystemExit("Browser replay requires an FFmpeg build with libx264.")

    from backend.app.main import app

    # Register static assets last so API and WebSocket routes take precedence.
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
