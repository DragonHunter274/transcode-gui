import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", "/media")).resolve()
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data")).resolve()

MEDIA_TYPES = {
    ".mkv":  "video/x-matroska",
    ".mp4":  "video/mp4",
    ".webm": "video/webm",
    ".avi":  "video/x-msvideo",
    ".mov":  "video/quicktime",
    ".ts":   "video/mp2t",
    ".m4v":  "video/mp4",
    ".m2ts": "video/mp2t",
}

router = APIRouter()


def _is_allowed(path: Path) -> bool:
    resolved = path.resolve()
    try:
        resolved.relative_to(MEDIA_ROOT)
        return True
    except ValueError:
        pass
    try:
        resolved.relative_to(DATA_DIR)
        return True
    except ValueError:
        pass
    return False


@router.get("/video")
async def stream_video(path: str = Query(...)):
    p = Path(path)
    if not _is_allowed(p):
        raise HTTPException(403, "Path not allowed")
    if not p.exists():
        raise HTTPException(404, "File not found")
    media_type = MEDIA_TYPES.get(p.suffix.lower(), "video/octet-stream")
    return FileResponse(p, media_type=media_type)
