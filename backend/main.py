import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from database import init_db, recover_interrupted_jobs
from worker import worker_loop
from routers import files, jobs, video


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    recover_interrupted_jobs()
    task = asyncio.create_task(worker_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="Transcoder", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(files.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(video.router, prefix="/api")

STATIC_DIR = Path(__file__).parent / "static"


# Serve Vite's hashed asset bundles
if (STATIC_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    index = STATIC_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return PlainTextResponse(
        "Frontend not built yet.\n"
        "Run:  cd frontend && npm install && npm run build\n",
        status_code=503,
    )
