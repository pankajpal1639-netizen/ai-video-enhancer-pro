# Video Compressor Studio

FastAPI + FFmpeg video utility. Modes: Smart Lossless (exact decoded video frames; output may be larger), High Quality (lossy compression), Smart Enhance (FFmpeg denoise/sharpen with output-size ceiling; not AI super-resolution). Optional audio removal, metadata removal and trimming. Requires Python 3.10+ and FFmpeg/FFprobe.

Run: `pip install -r requirements.txt` then `uvicorn app:app --host 0.0.0.0 --port 8000`. Telegram bot is optional and requires a private BOT_TOKEN environment variable. Add auth, quotas and rate limits before public production use.
