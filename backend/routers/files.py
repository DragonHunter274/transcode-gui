import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", "/media"))

VIDEO_EXTENSIONS = {
    ".mkv", ".mp4", ".avi", ".mov", ".ts", ".m2ts",
    ".m4v", ".webm", ".mpg", ".mpeg", ".wmv", ".flv",
}

router = APIRouter()


def _safe_path(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


@router.get("/files")
async def list_files(path: str = Query(default=None)):
    root = MEDIA_ROOT
    target = Path(path) if path else root

    if not _safe_path(target, root):
        raise HTTPException(403, "Path is outside media root")
    if not target.exists():
        raise HTTPException(404, "Directory not found")
    if not target.is_dir():
        raise HTTPException(400, "Not a directory")

    entries = []
    try:
        for entry in sorted(target.iterdir(), key=lambda e: (e.is_file(), e.name.lower())):
            if entry.name.startswith("."):
                continue
            if entry.is_file() and entry.suffix.lower() not in VIDEO_EXTENSIONS:
                continue

            size = None
            if entry.is_file():
                try:
                    size = entry.stat().st_size
                except OSError:
                    pass

            entries.append({
                "name": entry.name,
                "path": str(entry),
                "is_dir": entry.is_dir(),
                "size": size,
                "ext": entry.suffix.lower() if entry.is_file() else None,
            })
    except PermissionError as exc:
        raise HTTPException(403, str(exc))

    return {
        "path": str(target),
        "parent": str(target.parent) if str(target) != str(root) else None,
        "media_root": str(root),
        "entries": entries,
    }
