import os, uuid, shutil, subprocess, threading, json
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse\nfrom fastapi.staticfiles import StaticFiles

ROOT = Path(os.getenv("JOB_ROOT", "/tmp/jobs")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
AI_BIN = os.getenv("REALESRGAN_BIN", "")
AI_MODEL = os.getenv("REALESRGAN_MODEL", "realesrgan-x4plus")
AI_MODELS = os.getenv("REALESRGAN_MODELS_DIR", "")
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_BYTES", str(512 * 1024**2)))
CORS = os.getenv("ENHANCER_CORS_ORIGINS", "*").split(",")

app = FastAPI(title="AI Video Enhancer Pro")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in CORS], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

def run(cmd, check=True):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError((p.stderr or p.stdout)[-2500:])
    return p

def probe(path):
    p = run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate,r_frame_rate,duration","-of","json",str(path)])
    streams=json.loads(p.stdout).get("streams",[])
    if not streams: raise RuntimeError("No video stream found.")
    s=streams[0]
    fps=s.get("avg_frame_rate") or s.get("r_frame_rate") or "30/1"
    return {"width":int(s["width"]),"height":int(s["height"]),"fps":fps,"duration":float(s.get("duration") or 0)}

def update(job, **fields):
    meta=job/"status.json"
    data=json.loads(meta.read_text()) if meta.exists() else {}
    data.update(fields); meta.write_text(json.dumps(data))

def process_job(job, preset, scale, max_mb, source_info):
    src=job/"input_video"; out=job/"enhanced.mp4"
    try:
        update(job,status="processing",progress=2,message="Preparing video",engine="pending")
        filters={"light":"hqdn3d=1:1:4:4,unsharp=5:5:0.25:5:5:0",
                 "balanced":"hqdn3d=1.5:1.5:6:6,unsharp=5:5:0.45:5:5:0",
                 "strong":"hqdn3d=2:2:8:8,unsharp=5:5:0.65:5:5:0"}
        ai_available=bool(AI_BIN and Path(AI_BIN).exists() and scale in (2,4))
        engine="realesrgan_ncnn_vulkan" if ai_available else "ffmpeg_fallback"
        temp_video=job/"processed_video.mp4"
        if ai_available:
            frames=job/"frames"; enhanced=job/"enhanced_frames"
            frames.mkdir(); enhanced.mkdir()
            run(["ffmpeg","-y","-i",str(src),"-vsync","0",str(frames/"%08d.png")])
            all_frames=sorted(frames.glob("*.png"))
            if not all_frames: raise RuntimeError("Could not extract video frames.")
            for i, frame in enumerate(all_frames):
                dest=enhanced/frame.name
                cmd=[AI_BIN,"-i",str(frame),"-o",str(dest),"-s",str(scale),"-n",AI_MODEL]
                if AI_MODELS: cmd += ["-m",AI_MODELS]
                run(cmd)
                update(job,progress=5+int(75*(i+1)/len(all_frames)),message=f"AI restoration: frame {i+1}/{len(all_frames)}",engine=engine)
            run(["ffmpeg","-y","-framerate",source_info["fps"],"-i",str(enhanced/"%08d.png"),"-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p",str(temp_video)])
        else:
            if scale != 1:
                raise RuntimeError("2x/4x AI enhancement requires Real-ESRGAN executable and model files. AI upscaling is not enabled on this server yet.")
            run(["ffmpeg","-y","-i",str(src),"-map","0:v:0","-vf",filters[preset],"-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p","-fps_mode","passthrough","-an",str(temp_video)])
        update(job,progress=83,message="Muxing audio and optimizing file",engine=engine)
        base=["ffmpeg","-y","-i",str(temp_video),"-i",str(src),"-map","0:v:0","-map","1:a?","-c:v","libx264","-preset","medium","-pix_fmt","yuv420p","-fps_mode","passthrough","-c:a","aac","-b:a","128k","-shortest","-movflags","+faststart"]
        accepted=False
        for crf in ([20,23,26,29,32,35,38,41,44] if max_mb else [23]):
            cmd=base.copy(); idx=cmd.index("-pix_fmt"); cmd[idx:idx]=["-crf",str(crf)]; cmd += [str(out)]
            run(cmd)
            if not max_mb or out.stat().st_size <= max_mb*1024*1024:
                accepted=True; break
            out.unlink(missing_ok=True)
            update(job,progress=88,message=f"Adjusting compression (CRF {crf})",engine=engine)
        if not accepted: raise RuntimeError("Could not meet selected size target. Increase target and try again.")
        result=probe(out)
        update(job,status="done",progress=100,message="Enhancement complete",engine=engine,output_size=out.stat().st_size,output_width=result["width"],output_height=result["height"])
    except Exception as e:
        update(job,status="error",progress=0,message=str(e),engine="error")

@app.get("/health")
def health():
    return {"status":"ok","ai_available":bool(AI_BIN and Path(AI_BIN).exists()),"ai_model":AI_MODEL,"engine":"realesrgan_ncnn_vulkan" if AI_BIN and Path(AI_BIN).exists() else "ffmpeg_fallback"}

@app.post("/api/jobs")
async def create_job(video: UploadFile=File(...), preset: str=Form("balanced"), scale: int=Form(1), max_size_mb: float=Form(0)):
    if preset not in ("light","balanced","strong"): raise HTTPException(400,"Invalid preset.")
    if scale not in (1,2,4): raise HTTPException(400,"Scale must be 1, 2 or 4.")
    if max_size_mb < 0 or max_size_mb > 4096: raise HTTPException(400,"Invalid output size target.")
    job=ROOT/uuid.uuid4().hex; job.mkdir()
    src=job/"input_video"; total=0
    try:
        with src.open("wb") as f:
            while True:
                chunk=await video.read(1024*1024)
                if not chunk: break
                total+=len(chunk)
                if total>MAX_UPLOAD: raise HTTPException(413,"Upload exceeds server limit.")
                f.write(chunk)
        info=probe(src)
        update(job,status="queued",progress=0,message="Queued",engine="pending",original_name=video.filename,original_size=total,original_width=info["width"],original_height=info["height"],original_fps=info["fps"])
        threading.Thread(target=process_job,args=(job,preset,scale,max_size_mb,info),daemon=True).start()
        return {"job_id":job.name,"source":info}
    except Exception:
        shutil.rmtree(job,ignore_errors=True); raise

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    if not job_id.isalnum() or len(job_id)!=32: raise HTTPException(400,"Invalid job ID.")
    meta=ROOT/job_id/"status.json"
    if not meta.exists(): raise HTTPException(404,"Job not found.")
    return json.loads(meta.read_text())

@app.get("/api/jobs/{job_id}/download")
def download(job_id: str):
    if not job_id.isalnum() or len(job_id)!=32: raise HTTPException(400,"Invalid job ID.")
    out=ROOT/job_id/"enhanced.mp4"
    if not out.exists(): raise HTTPException(409,"Output is not ready.")
    return FileResponse(out,media_type="video/mp4",filename="enhanced-video.mp4")
\n\n# Serve the web client from the same Railway service so the UI and API share one origin.\nWEB_DIR = Path(__file__).parent / 'ai-video-enhancer-beta2' / 'website'\nif WEB_DIR.exists():\n    app.mount('/', StaticFiles(directory=str(WEB_DIR), html=True), name='web')\n