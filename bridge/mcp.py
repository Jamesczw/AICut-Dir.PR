"""Local stdio MCP for one configured Premiere working copy. No arbitrary scripts or paths."""
import sys,os,time,json,uuid,subprocess,math
from pathlib import Path
from contextvars import ContextVar
target=ContextVar('target',default=None)
def active():
 f=Q/'active.tsv'
 for _ in range(3):
  try:
   if time.time()-f.stat().st_mtime>6:return None
   a=f.read_text(encoding='utf-8-sig').strip().split('\t')
   if a==['NONE']:return None
   if len(a)==5 and a[0]=='AC2' and a[2] and Path(a[1]).suffix.lower()=='.prproj':return a[1:]
  except OSError:pass
  time.sleep(.025)
 return None
Q=Path(os.environ['APPDATA'])/'AIcutDirector'
def root():return Path((Q/'root.txt').read_text(encoding='utf-8-sig').strip())
def current_dir(a):
 base=root()
 if not a:return base
 import hashlib
 k=hashlib.sha256((os.path.normcase(a[0])+'\n'+a[1]).encode()).hexdigest()[:32]
 applied=base.parent.parent/'.director-projects'/k/'work'
 if applied.is_dir():return applied
 link=base/'legacy-target.json'
 if link.is_file():
  obj=json.loads(link.read_text(encoding='utf8'))
  if Path(obj['project'])==base/'Director.prproj'==Path(a[0]) and obj['sequence']==a[1]:return base
  return applied
 old=base/'回读.tsv'
 if old.is_file() and old.stat().st_size:
  h=old.read_text(encoding='utf-8-sig').splitlines()[0].split('\t')
  if len(h)>5 and Path(h[1])==base/'Director.prproj'==Path(a[0]) and h[5]==a[1]:return base
 return applied
def status():
 f=Q/'heartbeat.txt'
 a=active()
 return dict(activeProject=a[0] if a else None,activeSequence=a[3] if a else None,connected=f.exists() and time.time()-f.stat().st_mtime<6,version=f.read_text(encoding='utf-8-sig') if f.exists() else '',workspace=str(current_dir(a)),project=bool(a) if a else (root()/'Director.prproj').exists())
def invoke(op,seconds=0,sequence_key=''):
 if op=='status':return status()
 if op=='feedback':
  f=current_dir(active())/'feedback.jsonl'
  return [json.loads(x) for x in f.read_text(encoding='utf-8-sig').splitlines() if x] if f.exists() else []
 if op=='launch':
  exe=Path((Q/'premiere.txt').read_text(encoding='utf-8-sig').strip())
  if exe.name!='Adobe Premiere Pro.exe':raise ValueError('Premiere executable required')
  proj=root()/'Director.prproj'
  subprocess.Popen([str(exe)]+([str(proj)] if proj.exists() else []),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  return 'Launch requested. Check status.'
 if op in ('install','timeline-write') and not __import__('re').fullmatch('[a-f0-9]{32}',sequence_key):raise ValueError('Invalid key')
 if op not in ('create','read','seek','import','install','inventory','timeline-read','timeline-write'):raise ValueError('Unknown action')
 if op=='timeline-read' and not status()['connected']:
  # A long synchronous Premiere write blocks the CEP heartbeat until its next tick.
  for _ in range(40):
   time.sleep(.15)
   if status()['connected'] and active():break
 if not status()['connected']:raise RuntimeError('Open Window > Extensions > AiDir.Cut studioPR in Premiere')
 if not math.isfinite(seconds) or seconds<0:raise ValueError('seconds')
 if op=='create' and (root()/'Director.prproj').exists():raise FileExistsError('Refusing overwrite')
 uid=uuid.uuid4().hex
 req=Q/'request.txt';temp=Q/(uid+'.tmp');reply=Q/(uid+'.txt')
 ctx=target.get()
 if op in ('timeline-write','inventory','install') and not ctx:raise ValueError('请重连当前工程')
 params=[uid,op,str(int(time.time()*1000)),sequence_key or str(seconds)]
 if ctx:params.extend(ctx)
 temp.write_text('\n'.join(params),encoding='utf8')
 for attempt in range(120):
  try:temp.rename(req);break
  except FileExistsError:time.sleep(.1)
 else:
  temp.unlink(missing_ok=True);raise RuntimeError('Premiere 忙，请稍后重试')
 for _ in range(450):
  time.sleep(.2)
  if reply.exists():
   time.sleep(.15)
   s=reply.read_text(encoding='utf-8-sig')
   if not s:continue
   reply.unlink()
   if s.startswith('ERROR'):raise RuntimeError(s)
   if op in ('create','import'):(root()/'回读.tsv').write_text(s,encoding='utf-8-sig')
   if op=='read':
    h=s.splitlines()[0].split('\t')
    if len(h)>5:
     d=current_dir([h[1],h[5]])
     if d.is_dir():(d/'当前回读.tsv').write_text(s,encoding='utf-8-sig')
   return s
 raise TimeoutError('Check Premiere for dialogs and read before retrying')
ops=dict(status='Check panel heartbeat and working project',launch='Launch configured Premiere and open working copy if present',create='Create a NEW Director.prproj and import timeline.xml. Never overwrite.',read='Read active sequence, media state and clip times in the active saved project',seek='Position Premiere playhead at seconds',feedback='List review notes and resolutions', **{'import':'Retry timeline.xml only into an empty Director project'})
def handle(m):
 method=m['method'];p=m.get('params',{})
 if method=='initialize':return dict(protocolVersion=p.get('protocolVersion','2024-11-05'),capabilities={'tools':{}},serverInfo=dict(name='ai-cut-premiere',version='1.0.0'))
 if method=='ping':return {}
 if method=='tools/list':return {'tools':[dict(name='premiere_'+k,description=v,inputSchema=dict(type='object',properties={'seconds':{'type':'number','minimum':0}} if k=='seek' else {},required=['seconds'] if k=='seek' else [],additionalProperties=False)) for k,v in ops.items()]}
 if method=='tools/call':
  try:
   k=p['name'].removeprefix('premiere_')
   if k=='seek' and 'seconds' not in p.get('arguments',{}):raise ValueError('seconds required')
   r=invoke(k,**p.get('arguments',{}))
   return dict(content=[dict(type='text',text=r if isinstance(r,str) else json.dumps(r,ensure_ascii=False))])
  except Exception as e:return dict(isError=True,content=[dict(type='text',text=str(e))])
 raise ValueError('Unknown method')
if __name__=='__main__':
 sys.stdout.reconfigure(encoding='utf8')
 if len(sys.argv)>1:print(invoke(sys.argv[1],float(sys.argv[2]) if len(sys.argv)>2 else 0))
 else:
  for line in sys.stdin.buffer:
   m={}
   try:
    m=json.loads(line)
    if 'id' not in m:continue
    res={'result':handle(m)}
   except Exception as e:res={'error':{'code':-32601,'message':str(e)}}
   print(json.dumps(dict(jsonrpc='2.0',id=m.get('id'),**res)),flush=True)
