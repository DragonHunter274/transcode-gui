# Stage 1: Build Svelte frontend
FROM node:20-alpine AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Build ab-av1 from source (guarantees correct arch binary)
FROM rust:slim AS ab-av1
RUN cargo install ab-av1

# Stage 3: Runtime
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    xz-utils \
    && rm -rf /var/lib/apt/lists/*

# Download static ffmpeg with libvmaf from BtbN GPL builds
RUN python3 - <<'PYEOF'
import os, subprocess, urllib.request

arch = subprocess.check_output(['uname', '-m']).decode().strip()
ff_arch = {'x86_64': 'linux64', 'aarch64': 'linuxarm64'}.get(arch, 'linux64')
url = f'https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-{ff_arch}-gpl.tar.xz'
print(f'Downloading ffmpeg: {url}')
urllib.request.urlretrieve(url, '/tmp/ff.tar.xz')
subprocess.run(
    ['tar', 'xJ', '-C', '/usr/local/bin', '--strip-components=2',
     '--wildcards', '*/bin/ffmpeg', '*/bin/ffprobe', '-f', '/tmp/ff.tar.xz'],
    check=True,
)
os.unlink('/tmp/ff.tar.xz')
print('ffmpeg installed')
PYEOF

COPY --from=ab-av1 /usr/local/cargo/bin/ab-av1 /usr/local/bin/ab-av1

WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend /frontend/dist ./static

VOLUME /data
VOLUME /media

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
