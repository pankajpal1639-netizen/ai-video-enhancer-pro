# AI Video Enhancer Pro — Beta

Responsive web app / installable PWA. This project uses FFmpeg denoising and sharpening, not a trained AI upscaling model.

Features: video upload, Light/Balanced/Strong presets, denoise/sharpen controls, original resolution and frame cadence intent, optional output-size ceiling, MP4 download.

Requires Python 3.11+ and FFmpeg. Run `pip install -r requirements.txt` then `uvicorn app:app --host 0.0.0.0 --port 8000`.

Production requirements not included in this beta: authentication, rate limits, quotas, durable job queue/storage, automatic cleanup policy, and trained AI/GPU model. Use HTTPS and do not upload sensitive videos to an untrusted host.
