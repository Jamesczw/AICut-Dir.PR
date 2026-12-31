"""本地参考音色管理与旁白制作。样声及其原文只传入本机子进程。"""
from pathlib import Path
import subprocess as sp,sys,os,re,json,wave,uuid,math
import numpy as np
from workflow import check
import captions
def base(w):return w.tools/'voice'
def ready(w):
 root=base(w)
 try:
  model=root/'models/qwen'
  config=json.loads((model/'config.json').read_text('utf8'))
  return (config['tts_model_type']=='base' and config['tts_model_size']=='1b7'
          and (root/'qwen/Scripts/python.exe').is_file()
          and (root/'qwen/Lib/site-packages/qwen_tts/__init__.py').is_file()
          and (model/'model.safetensors').stat().st_size==3857413744
          and (model/'speech_tokenizer/model.safetensors').stat().st_size==682293092
          and all((model/k).is_file() for k in ('generation_config.json','vocab.json','merges.txt','tokenizer_config.json','speech_tokenizer/config.json','speech_tokenizer/preprocessor_config.json')))
 except (OSError,ValueError,KeyError,TypeError):return False
def info(w,s,out):
 out['qwenReady']=ready(w)
 if s.get('reference'):
  out['reference']=w.register(s['reference'])
  if out['reference'] and not s.get('refWave'):
   try:
    with wave.open(s['reference']) as f:out['shortReference']=f.getnframes()<5*f.getframerate()
   except (wave.Error,OSError):out['shortReference']=True
 if s.get('preview'):out['preview']=w.register(s['preview'])
def sample_window(pcm):
 # 50 ms blocks. Favor sustained speech and quiet cuts near a ten-second span.
 n=len(pcm)
 check(n>=120000,f'参考声音时长不足，当前 {n/24000:.3f} 秒，至少需要 5 秒，请上传较长的单人干声。')
 if n<=360000:return 0,n
 level=np.sqrt(np.mean(pcm[:n//1200*1200].reshape(-1,1200).astype(float)**2,axis=1))
 threshold=max(50,np.percentile(level,90)*.09)
 active=np.r_[0,np.cumsum(level>threshold)]
 edges=np.r_[0,np.minimum(level[:-1],level[1:]),0]
 penalty=np.minimum(edges/threshold,2.)
 best=(-1e9,0,140)
 for size in range(100,min(300,len(level))+1):
  scores=(active[size:]-active[:-size])/size-.14*(penalty[size:]+penalty[:-size])-.0008*abs(200-size)
  i=int(scores.argmax())
  if scores[i]>best[0]:best=(scores[i],i,i+size)
 return best[1]*1200,best[2]*1200

def upload(w,s,src,name,span=None):
 import studio,sound
 studio.progress='正在本机读取样声、选取片段…'
 dest=studio.folder(w)/(uuid.uuid4().hex+'.reference.wav')
 r=sound.ff(w,'-protocol_whitelist','file,pipe','-i',src,'-t','120','-vn','-ac',1,'-ar',24000,'-f','s16le','-')
 check(not r.returncode and r.stdout,'样声无法解码，请换用可播放的 WAV 或 MP3。')
 pcm=np.frombuffer(r.stdout,'<i2')
 start,end=sample_window(pcm)
 if span is not None:
  start,end=[round(float(i)*24000) for i in span]
  check(0<=start<end<=len(pcm) and 120000<=end-start<=360000,'请在录音范围内选取 5–15 秒')
 step=max(1,math.ceil(len(pcm)/480))
 peaks=[int(x) for x in np.max(np.abs(np.pad(pcm.astype('i4'),(0,(-len(pcm))%step)).reshape(-1,step)),axis=1)]
 y=pcm[start:end]
 check(np.sqrt(np.mean(y.astype(float)**2))>50,'样声音量过低，请更换清晰人声')
 with wave.open(str(dest),'wb') as a:
  a.setnchannels(1);a.setsampwidth(2);a.setframerate(24000);a.writeframes(y.tobytes())
 seconds=len(y)/24000
 info=(f'自动选取 {start/24000:.2f}–{end/24000:.2f} 秒 · ' if len(pcm)>360000 or span else '完整样声 · ')+f'{seconds:.2f} 秒'
 if span:info=f'手动选取 {start/24000:.2f}–{end/24000:.2f} 秒 · {seconds:.2f} 秒'
 s.update(refSource=str(src),refWave=dict(peaks=peaks,duration=len(pcm)/24000,start=start/24000,end=end/24000,quality=('存在削波风险' if np.max(np.abs(y.astype('i4')))>=32760 else '未检测到削波')+' · 均方根 '+str(round(20*np.log10(np.sqrt(np.mean(y.astype(float)**2))/32768),1))+' dBFS'))
 s.update(reference=str(dest),refName=name,refRange=info,preview=None,refText='',engine=None)
 studio.progress='正在本机识别样声原文…'
 p=dest.with_suffix('.json')
 p.write_text(json.dumps(dict(project=str(w.tools.parent/"project"),tracks=[[0,seconds,0,str(dest)]])),encoding='utf8')
 try:
  r=sp.run([sys.executable,'-B',str(Path(captions.__file__).resolve()),str(p)],cwd=base(w).parent/'speech',capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=45)
  if not r.returncode:s['refText']=''.join(a[2] for a in json.loads(p.with_suffix('.jsonl').read_text(encoding='utf8')))
 except (OSError,sp.TimeoutExpired,ValueError,TypeError,IndexError,KeyError):pass
 return '已导入样声，请逐字校对识别结果' if s['refText'] else '已导入样声，请手动填写对应原文'
def produce(w,s,preview=False):
 import studio
 check(s.get('reference') and Path(s['reference']).is_file() and s.get('refText','').strip(),'请上传样声并填写样声原文')
 check(preview or s.get('preview'),'请先克隆声音')
 with wave.open(str(s['reference'])) as source:
  check(source.getnframes()>=5*source.getframerate(),'参考声音时长不足，至少需要 5 秒，请重新上传并绑定样声。')
 check(ready(w),'Qwen3-TTS 1.7B Base 环境或权重缺失，请检查本机 .director-tools/voice。')
 cwd=base(w).resolve()
 exe=cwd/'qwen/Scripts/python.exe'
 out=studio.folder(w)/uuid.uuid4().hex;out.mkdir()
 rows=[]
 for c in s['shots']:
  text='，'.join(v.strip() for v in (c['line'],c['voice']) if v.strip())
  rate=c.get('prosody',[0])[0] if not preview else 0
  rows.append(dict(text=text,speed=c.get('styleSpeed',round(1+rate*.055,3)),pitch=c.get('prosody',[0,0])[1] if len(c.get('prosody',[]))>1 else 0,stylePitch=c.get('stylePitch',0)) if text else None)
 if preview:rows=[dict(text=s.get('audition') or next((r['text'][:32] for r in rows if r),'你好，这是一段声音克隆试听，请确认音色和语速。'),speed=1)]
 check(any(rows),'请先填写台词或旁白')
 from voice_desk import spoken
 cfg=s.get('settings',{})
 for item in rows:
  if item:
   item['text']=spoken(item['text'],s.get('lexicon',{}))
   item['pause']=cfg.get('pause',0)
 job=dict(actor=s.get('actor',''),ref=s['reference'],prompt=s['refText'],out=str(out),items=rows)
 env=dict(os.environ,PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONNOUSERSITE='1',
          HF_HOME=str(cwd/'cache/hf'),TORCH_HOME=str(cwd/'cache/torch'),NUMBA_CACHE_DIR=str(cwd/'cache/numba'),CUDA_CACHE_PATH=str(cwd/'cache/cuda'))
 env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
 env['PATH']=str(cwd/'bin')+os.pathsep+env.get('PATH','')
 studio.progress='正在加载本机 Qwen3-TTS…'
 import voice_pool
 voice_pool.run(w,exe,cwd,env,job)
 files=[]
 for i,r in enumerate(rows):
  if not r:files.append(None);continue
  f=out/(str(i)+'.wav');dest=out/(str(i)+'_48k.wav')
  if not f.is_file():
   if preview:raise ValueError('已中止试听，原样声保留。' if voice_pool.stopped() else '未完成试音，请检查样声和台词。')
   files.append(None);continue
  pitch=2**((cfg.get('pitch',0)+r.get('pitch',0)*.3+r.get('stylePitch',0))/12)
  speed=max(.6,min(1.5,r['speed']*cfg.get('speed',1)))
  af=f'aresample=48000,asetrate={round(48000*pitch)},aresample=48000,atempo={speed/pitch}'
  if cfg.get('normalize',True):af+=',loudnorm=I=-18:TP=-2:LRA=9'
  af+=f",volume={cfg.get('gain',0)}dB,alimiter=limit=0.97:level=false:latency=true"
  try:studio.encode(w,'-i',f,'-af',af,'-ac',1,'-ar',48000,'-c:a','pcm_s16le',dest)
  except ValueError:
   if preview:raise
   files.append(None);continue
  files.append(dest)
 return files
