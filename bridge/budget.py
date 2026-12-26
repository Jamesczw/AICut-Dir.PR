import subprocess as sp,json,threading,time,tempfile,os,hashlib
from pathlib import Path
from contextvars import ContextVar
from workflow import check
def probe(exe,env,d):
 p=sp.Popen([exe,'app-server'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,cwd=d,env=env,creationflags=sp.CREATE_NO_WINDOW)
 timer=threading.Timer(16,p.kill);timer.start()
 try:
  def send(method,i=None,params={}):
   msg=dict(method=method,params=params)
   if i:msg['id']=i
   p.stdin.write((json.dumps(msg)+'\n').encode());p.stdin.flush()
   if i:
    for line in p.stdout:
     obj=json.loads(line)
     if obj.get('id')==i:return obj['result']
    raise ValueError('无法读取 Agent 额度')
  send('initialize',1,dict(clientInfo=dict(name='ai_cut',version='1.0')))
  send('initialized')
  return send('account/rateLimits/read',2)['rateLimits']
 finally:
  timer.cancel();p.kill();p.wait()

cancel_event=ContextVar('cancel_event',default=None)
current=ContextVar('quota',default=None)
mutex=threading.RLock()
def bind(w):
 import agent_host
 p=getattr(w,'target',None)
 name=os.path.normcase(os.path.realpath(p[0] if p else w.project))
 if agent_host.external():name+='|agent='+agent_host.config['name']
 f=w.tools.parent/'.director-projects'/'usage'/(hashlib.sha256(name.encode()).hexdigest()+'.json')
 current.set(f)
 return f

def read(f):
 day=time.strftime('%Y-%m-%d')
 old=json.loads(f.read_text('utf8')) if f.exists() else {}
 if old.get('day')==day:return old
 return dict(day=day,total=0,base=0,paused=False,notice='',revision=old.get('revision',-1)+1,warning=False,account=None,minutes=None,reason='')
def save(f,s):
 f.parent.mkdir(exist_ok=True,parents=True)
 s['revision']+=1
 temp=f.with_suffix('.tmp');temp.write_text(json.dumps(s),'utf8');temp.replace(f)
 return s
def action(f,x=None):
 with mutex:
  s=read(f)
  if not x:return s
  check(x.get('day')==s['day'] and x.get('revision')==s['revision'],'用量已更新，请重新确认')
  op=x.get('op')
  if op=='resume':
   check(s['paused'],'尚未暂停')
   s.update(base=s['total'],warning=False,paused=False,reason='',notice='')
  elif op=='pause':s.update(paused=True,notice='',reason='已暂停')
  elif op=='ack':s['notice']=''
  else:raise ValueError('无效用量操作')
  return save(f,s)
def check_open():
 f=current.get()
 if f:check(not action(f)['paused'],'本工程 Agent 已暂停，请在顶部选择重新开启。')
def record_usage(f,raw):
 # Only aggregate turn counts. Never persist prompts or model output.
 tokens=reported=0
 for line in (raw or b'').splitlines():
  try:
   event=json.loads(line)
   if event.get('type')!='turn.completed':continue
   u=event['usage']
   tokens+=max(0,int(u['input_tokens']))+max(0,int(u['output_tokens']))
   reported+=1
  except (AttributeError,ValueError,KeyError,TypeError):continue
 with mutex:
  s=read(f)
  s['calls']=s.get('calls',0)+1
  s['tokens']=s.get('tokens',0)+tokens
  s['reported']=s.get('reported',0)+int(bool(reported))
  save(f,s)

def delta(f,a,b,initial=False):
 with mutex:
  s=read(f)
  now=time.time()
  prior=s.get('sample',{})
  # Coalesce overlapping calls and bridge short gaps between batches.
  stamp=a.get('_at',0)
  last=prior.get('_at') or 0
  if stamp and last>b.get('_at',now):return
  if (initial and 0<=now-last<=45) or (not initial and stamp and last>=stamp):
   a=prior
  elif stamp and not initial and time.strftime('%Y-%m-%d',time.localtime(stamp))!=s['day']:
   a=b
  diff=b['usedPercent']-a['usedPercent']
  if a.get('windowDurationMins')!=b.get('windowDurationMins'):diff=0
  elif a.get('resetsAt') and b.get('resetsAt') and a['resetsAt']!=b['resetsAt']:diff=b['usedPercent']
  s['sample']={k:b.get(k) for k in ('usedPercent','resetsAt','windowDurationMins','_at')}
  s['sample']['_at']=b.get('_at',now)
  s['total']=round(s['total']+max(0,diff),4)
  s.update(account=b['usedPercent'],minutes=b.get('windowDurationMins'))
  spent=s['total']-s['base']
  if spent>15 and not s['paused']:s.update(paused=True,notice='stop',reason='本轮超过 15%')
  elif spent>8 and not s['warning'] and not s['paused']:s.update(warning=True,notice='warn')
  save(f,s)
def measure(f,exe,env,d):
 try:
  a=probe(exe,env,d)['primary']
  assert 0<=a['usedPercent']<=100
  return dict(a,_at=time.time())
 except Exception:
  with mutex:
   s=read(f);s.update(paused=True,notice='stop',reason='账号用量读取失败，无法计量');save(f,s)
  raise ValueError('无法读取账号用量，已暂停本工程 Agent')
# A trailing sample can arrive after the last turn. Only measure the most
# recent batch and never reassign a different project's later activity.
epoch=0
def trailing(f,exe,env,last,serial):
 def sample():
  try:
   with mutex:
    if epoch!=serial or read(f)['paused']:return
   with tempfile.TemporaryDirectory() as tmp:
    window=probe(exe,env,tmp)['primary']
   if not 0<=window['usedPercent']<=100:return
   with mutex:
    if epoch==serial and not read(f)['paused']:
     delta(f,last,dict(window,_at=time.time()))
  except Exception:
   # Optional delayed sample. Required preflight is still enforced.
   return
 timer=threading.Timer(12,sample);timer.daemon=True;timer.start()

def run(cmd,**kw):
 global epoch
 f=current.get()
 if not f:return sp.run(cmd,**kw)
 check_open()
 with mutex:
  epoch+=1;serial=epoch
 args=(f,cmd[0],kw['env'],kw['cwd'])
 a=measure(*args)
 delta(f,a,a,initial=True);check_open()
 data=kw.pop('input');timeout=kw.pop('timeout');kw.pop('capture_output')
 p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,**kw)
 out=None
 start=last=time.monotonic()
 try:
  while True:
   if cancel_event.get() is not None and cancel_event.get().is_set():raise InterruptedError()
   try:
    out,err=p.communicate(data,timeout=2)
    return sp.CompletedProcess(cmd,p.returncode,out,err)
   except sp.TimeoutExpired:
    data=None
    if time.monotonic()-start>timeout:raise
    check_open()
    if time.monotonic()-last>=15:
     b=measure(*args);delta(f,a,b);a=b;last=time.monotonic();check_open()
 finally:
  if p.poll() is None:p.kill();p.communicate()
  record_usage(f,out)
  b=measure(*args);delta(f,a,b);check_open()
  trailing(f,cmd[0],kw['env'],b,serial)
