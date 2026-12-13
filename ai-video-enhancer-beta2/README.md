# AI Video Enhancer Pro — Beta 2 (Separate Web + Native Android)

This bundle contains three separately organized deliverables:
- website/: independent responsive website.
- android-app/: native Android Studio app project (Kotlin).
- backend/: shared FastAPI processing API used by both clients.

## Implemented
- Separate web UI and native Android UI.
- Upload, background job creation, progress polling, and MP4 download.
- Light / Balanced / Strong restoration settings.
- Optional 2x / 4x Real-ESRGAN-NCNN-Vulkan integration scaffold.
- FFmpeg fallback denoise + sharpen when AI executable is not installed.
- Before/after slider on website; Android preview/download.
- Output-size targeting with refusal when target cannot be met.
- FPS probing; no intentional resize in 1x mode.

## AI model setup
The executable and model weights are NOT bundled. Genuine AI restoration and 2x/4x require a compatible Real-ESRGAN-NCNN-Vulkan binary and model files, configured with REALESRGAN_BIN, REALESRGAN_MODEL and REALESRGAN_MODELS_DIR. Without these, engine reports FFmpeg fallback.

## Production limitations
This is beta source, not a signed APK or complete production service. Add HTTPS, authentication, quotas, persistent queue/storage, cleanup, malware scanning and user isolation before public use. GPU availability depends on host hardware and Vulkan support. Strict size caps can reduce quality.