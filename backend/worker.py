import asyncio
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from database import get_all_jobs, get_job, update_job

ENCODE_THREADS = int(os.environ.get("ENCODE_THREADS", "2"))
STAGING_DIR = os.environ.get("STAGING_DIR")
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", "/media")

# SSE subscriber queues — one per connected client
_subscribers: set[asyncio.Queue] = set()


def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    _subscribers.add(q)
    return q


def unsubscribe(q: asyncio.Queue):
    _subscribers.discard(q)


async def broadcast(event_type: str, payload: dict):
    msg = json.dumps({"type": event_type, "data": payload})
    for q in list(_subscribers):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


def output_path_for(source_path: str) -> str:
    p = Path(source_path)
    out_name = p.stem + ".h265.mkv"
    if STAGING_DIR:
        try:
            rel = p.parent.relative_to(MEDIA_ROOT)
            return str(Path(STAGING_DIR) / rel / out_name)
        except ValueError:
            return str(Path(STAGING_DIR) / out_name)
    return str(p.with_name(out_name))


async def _get_duration(path: str) -> float | None:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await proc.communicate()
        return float(json.loads(stdout)["format"]["duration"])
    except Exception:
        return None


SAMPLE_DURATION = os.environ.get("SAMPLE_DURATION", "4")  # seconds per sample clip


async def _run_crf_search(job: dict) -> float:
    cmd = [
        "ab-av1", "crf-search",
        "--encoder", "libx265",
        "--input", job["source_path"],
        "--min-vmaf", str(job["vmaf_target"]),
        "--preset", "slow",
        "--samples", "4",
        "--sample-duration", SAMPLE_DURATION,
        "--crf-increment", "1",  # integer steps; 0.1 default wastes iterations
        "--enc", f"x265-params=pools={ENCODE_THREADS}:frame-threads=1",
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    update_job(job["id"], process_pid=proc.pid)

    crf: float | None = None
    log_lines: list[str] = []

    async for raw in proc.stdout:
        line = raw.decode(errors="replace").rstrip()
        log_lines = (log_lines + [line])[-80:]
        # ab-av1 outputs "crf 28 VMAF 95.2 ..." — capture float, last match wins
        m = re.search(r"\bcrf\s+([\d.]+)", line, re.IGNORECASE)
        if m:
            crf = float(m.group(1))
        update_job(job["id"], log_tail="\n".join(log_lines))
        await broadcast("job_update", get_job(job["id"]))

    await proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ab-av1 crf-search exited with code {proc.returncode}")
    if crf is None:
        raise RuntimeError("crf-search produced no CRF value — check log")
    return crf


async def _run_encode(job: dict, crf: float) -> None:
    source = job["source_path"]
    output = job["output_path"]
    duration = await _get_duration(source)

    Path(output).parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-i", source,
        "-c:v", "libx265",
        "-crf", str(crf),
        "-preset", "slow",
        "-x265-params", f"pools={ENCODE_THREADS}:frame-threads=1",
        "-threads", str(ENCODE_THREADS),
        "-c:a", "copy",
        "-c:s", "copy",
        "-map", "0",
        "-progress", "pipe:1",
        "-nostats",
        "-loglevel", "error",
        output,
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    update_job(job["id"], process_pid=proc.pid)

    progress_buf: dict[str, str] = {}
    async for raw in proc.stdout:
        line = raw.decode(errors="replace").rstrip()
        if "=" in line:
            k, _, v = line.partition("=")
            progress_buf[k.strip()] = v.strip()

        raw_ms = progress_buf.get("out_time_ms", "N/A")
        if raw_ms not in ("N/A", "") and duration:
            elapsed_s = int(raw_ms) / 1_000_000
            pct = min(99.9, elapsed_s / duration * 100)
            update_job(job["id"], encoding_progress=round(pct, 1))
            await broadcast("job_update", get_job(job["id"]))

    stderr_bytes = await proc.stderr.read()
    await proc.wait()

    if proc.returncode != 0:
        err = stderr_bytes.decode(errors="replace").strip()[-500:]
        raise RuntimeError(f"ffmpeg exited {proc.returncode}: {err}")


async def process_job(job_id: int):
    job = get_job(job_id)
    if not job:
        return

    output = output_path_for(job["source_path"])
    now = datetime.now(timezone.utc).isoformat()

    try:
        update_job(job_id,
            status="crf_searching",
            output_path=output,
            started_at=now,
            encoding_progress=0,
            error_message=None,
            log_tail=None,
        )
        await broadcast("job_update", get_job(job_id))

        crf = await _run_crf_search(get_job(job_id))

        update_job(job_id, status="encoding", crf=crf, encoding_progress=0)
        await broadcast("job_update", get_job(job_id))

        await _run_encode(get_job(job_id), crf)

        out_size = Path(output).stat().st_size if Path(output).exists() else None
        update_job(job_id,
            status="done",
            output_size=out_size,
            encoding_progress=100,
            completed_at=datetime.now(timezone.utc).isoformat(),
            process_pid=None,
        )
        await broadcast("job_update", get_job(job_id))

    except asyncio.CancelledError:
        update_job(job_id, status="pending", process_pid=None)
        await broadcast("job_update", get_job(job_id))
        raise
    except Exception as exc:
        update_job(job_id,
            status="failed",
            error_message=str(exc)[:1000],
            process_pid=None,
        )
        await broadcast("job_update", get_job(job_id))


async def worker_loop():
    """Processes one job at a time from the pending queue."""
    while True:
        try:
            pending = [j for j in get_all_jobs() if j["status"] == "pending"]
            if pending:
                await process_job(pending[0]["id"])
            else:
                await asyncio.sleep(3)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[worker] unexpected error: {exc}")
            await asyncio.sleep(5)
