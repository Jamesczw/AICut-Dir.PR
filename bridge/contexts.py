"""One local workspace per saved Premiere project and sequence. No implicit writes to a fallback sequence."""
import hashlib,json,threading,subprocess,sys,os
from pathlib import Path
import mcp
from workflow import Flow,check,DIRECTOR
from contextvars import ContextVar
from collections import OrderedDict
guard=threading.RLock()
cache=OrderedDict()
selected=ContextVar('selected')
def key(path,seq):
 return hashlib.sha256((os.path.normcase(str(path))+'\n'+seq).encode()).hexdigest()[:32]
def info():
 a=mcp.active()
 if not a:return dict(scope='',label='请保存工程、打开序列并重新打开新版扩展')
 return dict(scope=key(*a[:2]),label=Path(a[0]).name+' / '+a[3],fps=round(254016000000/int(a[2]),3))
def resolve(base,scope):
 a=mcp.active()
 check(scope and a and key(*a[:2])==scope,'当前工程或序列已切换，请重新加载')
 import clockrate
 clockrate.configure(a[2])
 mcp.target.set(tuple(a[:2]))
 with guard:
  if scope not in cache:
   if base.d==mcp.root() and mcp.current_dir(a)==base.d:
    w=Flow(base.d,dict(base.meta))
   else:
    project=base.project.parent/'.director-projects'/scope
    d=project/'work';d.mkdir(parents=True,exist_ok=True)
    if not (project/'director.json').exists():
     r=subprocess.run([sys.executable,'-B',DIRECTOR,project,'init','--panel'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
     check(not r.returncode,'序列工作区初始化失败，请检查写入权限')
    view=d/'review'
    w=Flow(d,dict(name=a[3],fps=25,frames=0,review=str(view),video=[[]],audio=[[]]))
    (project/'target.json').write_text(json.dumps(dict(path=a[0],sequenceID=a[1],name=a[3]),ensure_ascii=False),encoding='utf8')
   w.target=tuple(a[:2]);w.scope=scope;w.tools=base.project.parent/'.director-tools'
   cache[scope]=w
   if len(cache)>16:cache.popitem(last=False)
  w=cache[scope];cache.move_to_end(scope)
  check(w.target==tuple(a[:2]),'工程身份不匹配')
  clockrate.configure(a[2],w.meta.get('size'))
  w.label=Path(a[0]).name+' / '+a[3]
  selected.set(w)
  return w
def refresh(w):
 import direct
 h,data=direct.current(w,allow_empty=True,inspect=True)
 return h,data
def publish(w,h,data):
 import direct
 def lane(k):
  return [[r[3] or '片段',*direct.frames(r),r[6]] for r in data if r[0]==k]
 video=lane('V1')
 previous=w.meta['video'][0]
 if [(c[1],c[2]) for c in previous]!=[(c[1],c[2]) for c in video]:
  w.thumbs=[]
  w.meta['retimed']=True
 from clockrate import fps
 w.meta=dict(w.meta,fps=fps(),name=h[2],frames=max((x[2] for x in video),default=0),video=[video],audio=[lane('A1')],size=h[4],timebase=h[8])
 w.clips=data;w.clipHeader=h
def verify(w):
 a=mcp.active()
 check(a and tuple(a[:2])==w.target,'工程或序列已切换，本次操作已停止')

