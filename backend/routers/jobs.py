import asyncio
import json
import os
import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from database import create_job, delete_job, get_all_jobs, get_job, update_job
from worker import broadcast, subscribe, unsubscribe, output_path_for

router = APIRouter()


class CreateJobRequest(BaseModel):
    source_path: str
    vmaf_target: float = float(os.environ.get("VMAF_DEFAULT", "95"))


@router.get("/jobs")
async def list_jobs():
    return get_all_jobs()


@router.post("/jobs", status_code=201)
async def add_job(req: CreateJobRequest):
    p = Path(req.source_path)
    if not p.exists():
        raise HTTPException(404, "Source file not found")

    active = [
        j for j in get_all_jobs()
        if j["source_path"] == req.source_path and j["status"] != "done"
    ]
    if active:
        raise HTTPException(409, "File is already in the queue")

    job = create_job(req.source_path, req.vmaf_target)
    await broadcast("job_created", job)
    return job


@router.delete("/jobs/{job_id}")
async def remove_job(job_id: int):
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] in ("crf_searching", "encoding"):
        raise HTTPException(409, "Cannot remove an active job — wait for it to finish")
    delete_job(job_id)
    await broadcast("job_deleted", {"id": job_id})
    return {"ok": True}


@router.post("/jobs/{job_id}/requeue")
async def requeue_job(job_id: int):
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] not in ("failed", "cancelled"):
        raise HTTPException(409, "Only failed or cancelled jobs can be requeued")
    update_job(job_id, status="pending", error_message=None, encoding_progress=0, log_tail=None)
    await broadcast("job_update", get_job(job_id))
    return get_job(job_id)


@router.post("/jobs/{job_id}/mark-done")
async def mark_done(job_id: int):
    """Mark a failed job as done when the output file already exists on disk."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] not in ("failed", "cancelled"):
        raise HTTPException(409, "Only failed or cancelled jobs can be marked done")
    if not job.get("output_path"):
        raise HTTPException(409, "Job has no output path recorded")

    output = Path(job["output_path"])
    if not output.exists():
        raise HTTPException(404, f"Output file not found: {output}")

    output_size = output.stat().st_size
    update_job(job_id,
        status="done",
        output_size=output_size,
        encoding_progress=100,
        error_message=None,
    )
    await broadcast("job_update", get_job(job_id))
    return get_job(job_id)


@router.post("/jobs/{job_id}/keep")
async def keep_transcoded(job_id: int):
    """Delete source, rename transcoded file to source path."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] != "done":
        raise HTTPException(409, "Job is not complete")

    source = Path(job["source_path"])
    output = Path(job["output_path"])

    if not output.exists():
        raise HTTPException(404, "Transcoded file not found on disk")

    # Replace original: delete source, move output to source stem + .mkv.
    # shutil.move handles cross-filesystem moves (staging vol → media vol).
    final = source.with_suffix(".mkv")
    if source.exists():
        source.unlink()
    shutil.move(str(output), str(final))

    delete_job(job_id)
    await broadcast("job_deleted", {"id": job_id})
    return {"ok": True, "final_path": str(final)}


@router.post("/jobs/{job_id}/discard")
async def discard_transcoded(job_id: int):
    """Delete transcoded file, keep original."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] != "done":
        raise HTTPException(409, "Job is not complete")

    output = Path(job["output_path"])
    if output.exists():
        output.unlink()

    delete_job(job_id)
    await broadcast("job_deleted", {"id": job_id})
    return {"ok": True}


@router.get("/events")
async def sse_events(request: Request):
    q = subscribe()

    async def generator():
        # Send current state to the newly connected client
        for job in get_all_jobs():
            yield {"data": json.dumps({"type": "job_update", "data": job})}

        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield {"data": msg}
                except asyncio.TimeoutError:
                    yield {"data": json.dumps({"type": "ping"})}
        finally:
            unsubscribe(q)

    return EventSourceResponse(generator())
