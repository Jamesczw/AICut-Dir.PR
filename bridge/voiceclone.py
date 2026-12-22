"""本地参考音色管理与旁白制作。样声及其原文只传入本机子进程。"""
from pathlib import Path
import subprocess as sp,sys,os,re,json,wave,uuid,math
import numpy as np
from workflow import check
import captions
def base(w):return w.tools/'clone'
def gpt(w):
 return next((p.parent.parent for p in (base(w)/'gpt').glob('*/runtime/python.exe') if (p.parent.parent/'GPT_SoVITS/pretrained_models/v2Pro/s2Gv2Pro.pth').exists()),None)
def info(w,s,out):
 out['gptReady']=bool(gpt(w))
 partial=base(w)/'GPT-SoVITS-v2pro-20250604-nvidia50.7z.part'
 if not out['gptReady'] and partial.is_file():out['gptStatus']='下载进度 '+str(round(partial.stat().st_size/88351449.25,1))+'%'
 if s.get('reference'):out['reference']=w.register(s['reference'])
 if s.get('preview'):out['preview']=w.register(s['preview'])
def upload(w,s,src,name):
 import studio
 dest=src.with_suffix('.reference.wav')
 studio.encode(w,'-i',src,'-t','10.5','-vn','-ac',1,'-ar',24000,'-c:a','pcm_s16le',dest)
 with wave.open(str(dest)) as a:
  seconds=a.getnframes()/24000
  y=np.frombuffer(a.readframes(a.getnframes()),'<i2').astype(float)
 check(3.05<=seconds<=10,'请选择 3.1–10 秒的单人干声，建议 5–8 秒')
 check(np.sqrt(np.mean(y*y))>50,'样声音量过低，请更换清晰人声')
 s.update(reference=str(dest),refName=name,preview=None,refText='',engine=None)
 studio.progress='正在本机识别样声原文…'
 p=dest.with_suffix('.json')
 p.write_text(json.dumps(dict(project=str(w.tools.parent/"project"),tracks=[[0,seconds,0,str(dest)]])),encoding='utf8')
 try:
  r=sp.run([sys.executable,'-B',str(Path(captions.__file__).resolve()),str(p)],cwd=base(w).parent/'speech',capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=45)
  if not r.returncode:s['refText']=''.join(a[2] for a in json.loads(p.with_suffix('.jsonl').read_text(encoding='utf8')))
 except (OSError,sp.TimeoutExpired):pass
 return '已导入样声，请逐字校对识别结果' if s['refText'] else '已导入样声，请手动填写对应原文'
def produce(w,s,preview=False):
 import studio
 check(s.get('reference') and Path(s['reference']).is_file() and s.get('refText','').strip(),'请上传样声并填写样声原文')
 check(preview or s.get('preview'),'请先克隆声音')
 engine=s.get('engine');check(engine in ('gpt','zip'),'请先选择克隆引擎')
 cwd=gpt(w) if engine=='gpt' else base(w)
 check(cwd,'GPT-SoVITS 未安装完成，请检查本地模型目录')
 exe=cwd/'runtime/python.exe' if engine=='gpt' else sys.executable
 out=studio.folder(w)/uuid.uuid4().hex;out.mkdir()
 rows=[]
 for c in s['shots']:
  text='，'.join(v.strip() for v in (c['line'],c['voice']) if v.strip())
  rate=c.get('prosody',[0])[0] if not preview else 0
  rows.append(dict(text=text,speed=round(1+rate*.055,3)) if text else None)
 if preview:rows=[dict(text=next((r['text'][:32] for r in rows if r),'你好，这是一段声音克隆试听，请确认音色和语速。'),speed=1)]
 check(any(rows),'请先填写台词或旁白')
 job=dict(base=str(base(w)),engine=engine,ref=s['reference'],prompt=s['refText'],out=str(out),items=rows)
 env=dict(os.environ,PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
 if engine=='gpt':env['PATH']=str(cwd/'runtime')+os.pathsep+str(cwd)+os.pathsep+env['PATH']
 studio.progress='正在本机合成克隆试听…' if preview else '正在用克隆音色生成旁白…'
 with (out/'worker.log').open('wb') as log:
  p=sp.Popen([exe,'-B',str(Path(__file__).with_name('clone_worker.py').resolve())],stdin=sp.PIPE,cwd=cwd,stdout=log,stderr=log,env=env,creationflags=sp.CREATE_NO_WINDOW)
  try:
   p.stdin.write(json.dumps(job).encode());p.stdin.close()
   for _ in range(180+120*len(rows)):
    if p.poll() is not None:break
    if not preview:studio.progress=s.get('actor','')+f' 本机配音 · 已生成 {len(list(out.glob("*.wav")))} / {sum(bool(r) for r in rows)} 句'
    try:p.wait(timeout=1);break
    except sp.TimeoutExpired:pass
   else:raise ValueError('本机合成超时')
  finally:
   if p.poll() is None:p.kill();p.wait()
 check(p.returncode==0,'克隆配音失败，未切换系统声音。日志 '+str(out/'worker.log'))
 files=[]
 for i,r in enumerate(rows):
  if not r:files.append(None);continue
  f=out/(str(i)+'.wav');dest=out/(str(i)+'_48k.wav')
  studio.encode(w,'-i',f,'-ac',1,'-ar',48000,'-c:a','pcm_s16le',dest)
  files.append(dest)
 return files
