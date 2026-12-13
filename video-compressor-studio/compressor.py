import os,json,subprocess
from pathlib import Path
MAX_UPLOAD_BYTES=int(os.getenv('MAX_UPLOAD_MB','500'))*1024*1024
def human_size(n):
 n=float(n)
 for u in ('B','KB','MB','GB','TB'):
  if n<1024 or u=='TB': return f'{n:.2f} {u}'
  n/=1024
def run(cmd):
 p=subprocess.run(cmd,capture_output=True,text=True,timeout=7200)
 if p.returncode: raise RuntimeError(p.stderr[-1500:])
def probe(path):
 p=subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(path)],capture_output=True,text=True,timeout=90)
 if p.returncode: raise RuntimeError(p.stderr[-1000:])
 return json.loads(p.stdout)
def optimize_video(src,dst,mode,remove_audio=False,strip_metadata=False,trim_start='',trim_end=''):
 if mode not in ('lossless','high','enhance'): raise ValueError('Invalid mode')
 info=probe(src); video=next((s for s in info.get('streams',[]) if s.get('codec_type')=='video'),None)
 if not video: raise ValueError('No video stream found')
 pix=video.get('pix_fmt','yuv420p'); base=['ffmpeg','-y','-hide_banner','-loglevel','error']
 if trim_start.strip(): base+=['-ss',trim_start.strip()]
 base+=['-i',str(src)]
 if trim_end.strip():
  def sec(s):
   n=0
   for x in s.split(':'): n=n*60+float(x)
   return n
  end=sec(trim_end); start=sec(trim_start) if trim_start.strip() else 0
  if end<=start: raise ValueError('Trim end must be after trim start')
  base+=['-t',str(end-start)]
 maps=['-map','0:v:0']
 if not remove_audio: maps+=['-map','0:a?']
 maps+=['-map','0:s?']
 meta=['-map_metadata','-1','-map_chapters','-1'] if strip_metadata else ['-map_metadata','0','-map_chapters','0']
 audio=[] if remove_audio else ['-c:a','copy']; common=base+maps+meta
 if mode=='lossless':
  candidates=[]
  for enc,opts in [('libx265',['-preset','slow','-x265-params','lossless=1']),('libx264',['-preset','veryslow','-qp','0'])]:
   tmp=dst.with_name(dst.stem+'_'+enc+'.mkv')
   try: run(common+['-c:v',enc,*opts,'-pix_fmt',pix]+audio+['-c:s','copy',str(tmp)]); candidates.append(tmp)
   except Exception: tmp.unlink(missing_ok=True)
  if not candidates: raise RuntimeError('No supported lossless encoder succeeded')
  best=min(candidates,key=lambda p:p.stat().st_size); best.replace(dst)
  for p in candidates: p.unlink(missing_ok=True)
 elif mode=='high':
  try: run(common+['-c:v','libx265','-preset','medium','-crf','24','-pix_fmt',pix]+audio+['-c:s','copy',str(dst)])
  except Exception: run(common+['-c:v','libx264','-preset','medium','-crf','21','-pix_fmt',pix]+audio+['-c:s','copy',str(dst)])
 else:
  vf='hqdn3d=1.2:1.2:3:3,unsharp=5:5:0.45:3:3:0'; source_size=src.stat().st_size; found=False
  for enc in ('libx265','libx264'):
   for crf in (18,20,22,24,26,28,30,32,34,36,38,40):
    tmp=dst.with_name(dst.stem+f'_{enc}_{crf}.mkv')
    try:
     run(common+['-vf',vf,'-c:v',enc,'-preset','medium','-crf',str(crf),'-pix_fmt',pix]+audio+['-c:s','copy',str(tmp)])
     if tmp.exists() and 0<tmp.stat().st_size<=source_size: tmp.replace(dst); found=True; break
    except Exception: pass
    tmp.unlink(missing_ok=True)
   if found: break
  if not found: raise RuntimeError('Could not make enhanced output fit within original file size')
 if not dst.exists() or not dst.stat().st_size: raise RuntimeError('No output created')
 if mode=='enhance' and dst.stat().st_size>src.stat().st_size: dst.unlink(missing_ok=True); raise RuntimeError('Output size cap check failed')
 return dst
