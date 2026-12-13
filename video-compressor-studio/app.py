import os,uuid,asyncio
from pathlib import Path
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from starlette.background import BackgroundTask
from compressor import optimize_video,human_size,MAX_UPLOAD_BYTES
from dotenv import load_dotenv
load_dotenv(); app=FastAPI(title='Video Compressor Studio'); app.mount('/static',StaticFiles(directory='static'),name='static'); templates=Jinja2Templates(directory='templates'); work=Path(os.getenv('WORK_DIR','work'));work.mkdir(exist_ok=True)
@app.get('/')
async def home(request:Request): return templates.TemplateResponse('index.html',{'request':request})
@app.get('/health')
async def health(): return {'status':'ok'}
@app.post('/compress')
async def compress(file:UploadFile=File(...),mode:str=Form(...),remove_audio:bool=Form(False),strip_metadata:bool=Form(False),trim_start:str=Form(''),trim_end:str=Form('')):
 if mode not in ('lossless','high','enhance'): raise HTTPException(400,'Invalid mode')
 ext=Path(file.filename or 'video.mp4').suffix.lower()
 if ext not in {'.mp4','.mkv','.mov','.avi','.webm','.m4v','.mpeg','.mpg'}: raise HTTPException(400,'Unsupported file')
 job=uuid.uuid4().hex;src=work/f'{job}{ext}';dst=work/f'{job}_result.mkv'
 try:
  total=0
  with src.open('wb') as f:
   while chunk:=await file.read(1024*1024):
    total+=len(chunk)
    if total>MAX_UPLOAD_BYTES: raise HTTPException(413,f'Upload limit is {human_size(MAX_UPLOAD_BYTES)}')
    f.write(chunk)
  if not total: raise HTTPException(400,'Empty upload')
  await asyncio.to_thread(optimize_video,src,dst,mode,remove_audio,strip_metadata,trim_start,trim_end)
  a,b=src.stat().st_size,dst.stat().st_size;diff=a-b
  summary=f'Reduced {human_size(diff)} ({diff/a*100:.1f}%).' if diff>0 else ('No size reduction; lossless output may be larger.' if diff<0 else 'Size unchanged.')
  if mode=='enhance': summary='FFmpeg cleanup with original-size ceiling. '+summary
  def clean(): src.unlink(missing_ok=True);dst.unlink(missing_ok=True)
  return FileResponse(dst,media_type='video/x-matroska',filename='video_compressed.mkv',headers={'X-Result-Summary':summary,'Access-Control-Expose-Headers':'X-Result-Summary'},background=BackgroundTask(clean))
 except HTTPException: src.unlink(missing_ok=True);dst.unlink(missing_ok=True);raise
 except Exception as e: src.unlink(missing_ok=True);dst.unlink(missing_ok=True);raise HTTPException(500,str(e)[-1000:])
 finally: await file.close()
