import agent_host as host_agent
"""Independent sequence handoff and persistent project-wide director lock."""
import os,hashlib,json,time
from pathlib import Path
from workflow import check

def keys(w):
 base=w.project.parent
 if base.name!='.director-projects':base=base/'.director-projects'
 project=os.path.normcase(os.path.realpath(w.target[0]))
 yield base/'manual'/(hashlib.sha256(project.encode('utf8')).hexdigest()+'.json')
 h=getattr(w,'clipHeader',[])
 if len(h)>15 and h[15].startswith('DOC:') and len(h[15])>12:
  yield base/'manual'/('doc-'+hashlib.sha256(h[15].encode('utf8')).hexdigest()+'.json')

def mode(w):
 if not getattr(w,'target',None):return ''
 if any(f.is_file() for f in keys(w)):return 'manual'
 return 'review' if (w.d/'director-native.json').is_file() else 'first'

def external_media(w):
 # A Agent-created cut can already exist in Premiere without a panel-native
 # director checkpoint. This only enables the single-shot return panel.
 if not getattr(w,'target',None) or not any(r[0]=='V1' for r in getattr(w,'clips',[])):return False
 import project_chat
 try:return project_chat.record(project_chat.workspace(w)).get('source') in ('codex','agent')
 except (OSError,ValueError):return False

def allow(w,path,op=''):
 state=mode(w)
 if not state:return
 director=path=='/creative' and str(op).startswith('director')
 if state=='manual':
  check(not director,'该工程已进入人工精修。请新建 Premiere 工程才能重新导演剪辑')
 if state!='first':return
 allowed={'/studio':['get'],'/studio-upload':['script'],'/decision':['check']}
 if path in ('/relay','/studio','/open-remotion','/motion') and external_media(w):
  allowed['/relay']=['open','reserve','sync','adopt','replace']
  allowed['/motion']=['studioPreview','apply']
  allowed['/studio'].append('composeBrief')
  if path=='/open-remotion':return
 check(director or path in ('/ime','/reference-cut') or op in allowed.get(path,[]),'请先在 Agent 导演完成原片粗剪并写入当前序列')

def synced(w,draft,rev,tracks):
 import edit_recipe
 from clockrate import fps
 links={}
 for lane,items in tracks.items():
  for r,job in zip((row for row in getattr(w,'clips',[]) if row[0]==lane),items):
   offset=job[4]/(254016000000 if lane=='A1' else fps())
   links[lane+':'+r[7]]=dict(path=r[6],inTime=offset,readTime=float(r[4]))
 edit_recipe.save_json(w.d/'director-native.json',dict(scope=w.scope,draft=draft,rev=rev,links=links,
  counts={k:len(v) for k,v in tracks.items()},at=time.time()))

def manual(w,x):
 import edit_recipe,studio,contexts
 contexts.verify(w)
 check(mode(w)=='review' and x.get('confirm') is True and x.get('scope')==w.scope,'请先核对当前工程的导演成片')
 check(studio.read(w)['rev']==x.get('rev'),'工作数据已更新，请刷新')
 record=json.loads((w.d/'director-native.json').read_text('utf8'))
 check(record['scope']==w.scope,'粗剪属于其他序列')
 for f in keys(w):
  edit_recipe.save_json(f,dict(project=w.target[0],draft=record['draft'],scope=w.scope,at=time.time()))
 return dict(message='已进入人工精修。本工程所有序列均已关闭 Agent 导演。')
