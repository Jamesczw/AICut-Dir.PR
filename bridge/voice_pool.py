"""Single local GPU worker. Scope-bound cancellation, idle expiry and per-line outputs."""
import atexit,json,threading,subprocess as sp,time,os,uuid
from pathlib import Path
from workflow import check
proc=None
timer=None
lock=threading.RLock()
active=None

def shutdown():
 global proc,timer
 with lock:
  if timer:timer.cancel();timer=None
  p=proc;proc=None
  if p and p.poll() is None:
   p.terminate()
   try:p.wait(4)
   except sp.TimeoutExpired:p.kill()
atexit.register(shutdown)

def task(w,fn):
 global active
 import budget
 event=threading.Event()
 active=(getattr(w,'scope',''),uuid.uuid4().hex,event)
 token=budget.cancel_event.set(event)
 try:return fn()
 finally:active=None;budget.cancel_event.reset(token)
def stopped():return active and active[2].is_set()
def stop(w,key):
 a=active
 check(a and (w.scope,key)==a[:2],'任务已结束或序列已变化')
 a[2].set()
 return dict(message='正在停止，保留已完成的候选…')
def progress(w):
 a=active
 return dict(voiceJob=a[1]) if a and a[0]==getattr(w,'scope','') else {}
def expire():
 with lock:
  if threading.current_thread() is timer:shutdown()
def run(w,exe,cwd,env,job):
 global proc,timer
 import studio
 out=Path(job['out']);count=sum(bool(i) for i in job['items'])
 with lock:
  if timer:timer.cancel()
  if stopped():return
  if proc is None or proc.poll() is not None:
   proc=sp.Popen([exe,'-B',str(Path(__file__).with_name('clone_worker.py').resolve())],stdin=sp.PIPE,cwd=cwd,stdout=sp.DEVNULL,stderr=sp.DEVNULL,env=env,creationflags=sp.CREATE_NO_WINDOW)
  start=time.monotonic()
  try:
   proc.stdin.write(json.dumps(job).encode()+b'\n');proc.stdin.flush()
   while not (out/'done').exists():
    if stopped():shutdown();return
    check(proc.poll() is None,'Qwen3-TTS 进程退出，请检查 GPU 和模型文件')
    n=len(list(out.glob('*.wav')))
    elapsed=time.monotonic()-start
    if (out/'ready').exists():
     studio.progress='Qwen3-TTS · '+safename(job)+' '+str(n)+' / '+str(count)+' 句'+(f' · 预计剩余 {round(elapsed*(count-n)/n)} 秒' if n else '')
    check(elapsed<180+120*count,'本机配音超时')
    time.sleep(.24)
   if (out/'error').exists():
    reason=(out/'error').read_text('utf8')
    shutdown()
    if not list(out.glob('*.wav')):raise ValueError(reason)
  except Exception:
   shutdown()
   if not list(out.glob('*.wav')):raise
  finally:
   if proc:
    timer=threading.Timer(180,expire);timer.daemon=True;timer.start()
def safename(job):return job.get('actor','') or '合成中'
