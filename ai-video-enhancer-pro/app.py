import os, shutil, subprocess, tempfile
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles

BASE=Path(__file__).parent; STATIC=BASE/'static'
MAX_UPLOAD_BYTES=int(os.getenv('MAX_UPLOAD_BYTES',str(2*1024*1024*1024)))
app=FastAPI(title='AI Video Enhancer Pro Beta')
app.mount('/static',StaticFiles(directory=STATIC),name='static')
@app.get('/',response_class=HTMLResponse)
def home(): return (STATIC/'index.html').read_text(encoding='utf-8')
@app.get('/health')
def health(): return {'status':'ok','engine':'FFmpeg beta'}
@app.post('/api/enhance')
async def enhance(video:UploadFile=File(...),preset:str=Form('balanced'),denoise:bool=Form(True),sharpen:bool=Form(True),max_size_mb:float=Form(0)):
    if not video.filename: raise HTTPException(400,'Choose a video first.')
    ext=Path(video.filename).suffix.lower()
    if ext not in {'.mp4','.mov','.mkv','.webm','.avi','.m4v'}: raise HTTPException(415,'Unsupported video format.')
    if preset not in {'light','balanced','strong'}: raise HTTPException(400,'Invalid enhancement preset.')
    if max_size_mb<0 or max_size_mb>2048: raise HTTPException(400,'Output size limit must be between 0 and 2048 MB.')
    work=Path(tempfile.mkdtemp(prefix='enhance_'))
    try:
        source=work/f'input{ext}'; output=work/'enhanced.mp4'; size=0
        with source.open('wb') as f:
            while True:
                chunk=await video.read(1024*1024)
                if not chunk: break
                size+=len(chunk)
                if size>MAX_UPLOAD_BYTES: raise HTTPException(413,'Video is larger than the server upload limit.')
                f.write(chunk)
        nr,sharp={'light':(1.0,0.25),'balanced':(1.5,0.45),'strong':(2.0,0.65)}[preset]
        filters=[]
        if denoise: filters.append(f'hqdn3d={nr}:{nr}:6:6')
        if sharpen: filters.append(f'unsharp=5:5:{sharp}:5:5:0')
        vf=','.join(filters) if filters else 'null'
        crfs=[20,23,26,29,32,35,38,41,44] if max_size_mb>0 else [23]
        limit=int(max_size_mb*1024*1024) if max_size_mb>0 else None
        for crf in crfs:
            cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(source),'-map','0:v:0','-map','0:a?','-vf',vf,'-c:v','libx264','-preset','medium','-crf',str(crf),'-pix_fmt','yuv420p','-fps_mode','passthrough','-c:a','aac','-b:a','128k','-movflags','+faststart',str(output)]
            result=subprocess.run(cmd,capture_output=True,text=True)
            if result.returncode: raise HTTPException(422,'Video processing failed. '+result.stderr[-1200:])
            if limit is None or output.stat().st_size<=limit: break
        else: raise HTTPException(422,'Could not meet size limit; no oversized file was returned.')
        if limit is not None and output.stat().st_size>limit: raise HTTPException(422,'Output exceeded size cap.')
        return FileResponse(output,media_type='video/mp4',filename='enhanced-video.mp4',background=BackgroundTask(shutil.rmtree,work,ignore_errors=True))
    except Exception:
        shutil.rmtree(work,ignore_errors=True); raise
if __name__=='__main__':
    import uvicorn; uvicorn.run('app:app',host='0.0.0.0',port=int(os.getenv('PORT','8000')))
