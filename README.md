# AI Video Enhancer Pro — combined source repository

This repository contains three separately preserved projects from the supplied ZIPs, plus the Railway API and Beta 2 web client.

## Deployed service
The Railway service runs the root FastAPI API and serves the Beta 2 web UI from `ai-video-enhancer-beta2/website`.

- Health endpoint: `/health`
- Job API: `/api/jobs`
- Job status: `/api/jobs/{job_id}`
- Download: `/api/jobs/{job_id}/download`

## Project folders
- `ai-video-enhancer-beta2/`: separate web UI, backend source and Android Studio project.
- `ai-video-enhancer-pro/`: PWA beta project.
- `video-compressor-studio/`: separate FastAPI + FFmpeg compression project.

## Important limitations
The live Railway API uses FFmpeg filters by default. Genuine Real-ESRGAN 2×/4× processing is not active unless its executable and model weights are configured. Video Compressor Studio and the PWA are published as source projects, not as separate live services yet. Android source is published, but no signed APK has been built. Jobs are stored on ephemeral server storage; do not rely on long-term file retention. Add authentication, quotas, durable storage, cleanup and resource limits before broad public use.
