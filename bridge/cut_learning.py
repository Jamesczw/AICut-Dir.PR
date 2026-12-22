"""Opt-in final cut comparison. Local snapshots and anonymous, reusable editing advice."""
from collections import Counter,defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import hashlib,json,re,gzip,statistics,xml.etree.ElementTree as ET
import astra,budget,direct,edit_recipe as er,studio,timeline
from clockrate import fps
from workflow import check

def key(text):return hashlib.sha256(str(text).casefold().encode('utf8')).hexdigest()
def read(f):return json.loads(f.read_text('utf8'))
def baseline(w,s):
 return w.d/'cut-learning'/(key(s.get('cutEpoch') or s.get('source',''))+'.json')
def capture(w,s):
 dest=baseline(w,s)
 if dest.exists():return
 er.save_json(dest,dict(scope=w.scope,draft=s['directorDraft'],hz=fps(),sources=list(dict.fromkeys(r[6] for r in w.clips if r[6])),clips=snapshot(w,s,w.clips)))
def snapshot(w,s,tracks):
 rows=[]
 lookup={str(Path(c['placed'])).casefold():c for c in s['shots'] if c.get('placed')}
 for r in tracks:
  lane=r[0];a,b=direct.frames(r)
  path=r[6];sec=direct.source_in(w,r)
  c=lookup.get(str(Path(path)).casefold()) if path else None
  if c and c.get('pick') in s['library'] and Path(path)!=Path(s['library'][c['pick']]['path']):
   path=s['library'][c['pick']]['path'];sec+=c.get('offset',0)
  rows.append([lane,round(a/fps(),3),round(b/fps(),3),key(path or r[3]),round(sec,3)])
 return rows
def original(w,s):
 import director_flow as df
 dest=baseline(w,s)
 if dest.exists():
  obj=read(dest);check(obj['scope']==w.scope,'初稿不属于本序列')
  return obj
 # Older projects only have the successfully applied director edit lists.
 check(s.get('directorDraft'),'当前序列没有导演初版，可选择普通定稿。未清理')
 d=df.taskdir(w,s.get('directorDraft'))
 check((d/'after.json').exists(),'缺少已铺排的导演初稿，无法比较，未清理')
 def identity(folder):
  return [(c['id'],c.get('original'),c.get('desc'),c.get('line')) for c in df.load(folder,'storyboard')]
 target=identity(d)
 for f in sorted(df.folder(w).glob('*/after.json'),key=lambda p:p.stat().st_mtime_ns):
  try:
   if df.load(f.parent,'meta')['scope']==w.scope and identity(f.parent)==target:
    d=f.parent;break
  except (OSError,KeyError,ValueError):continue
 meta=df.load(d,'meta');check(meta['scope']==w.scope,'旧初稿所属序列不同')
 media=df.load(d,'media');cuts=df.load(d,'final')['cuts'];mode=meta['config']['audio']
 hz=df.load(d,'audio').get('fps') or fps()
 rows=[]
 def add(lane,a,b,path,start):rows.append([lane,round(a/hz,3),round(b/hz,3),key(path),round(start,3)])
 for c in cuts:add('V1',c['a'],c['b'],media[c['src']]['path'],c['off']/hz)
 if mode=='keep':
  rows.extend(snapshot(w,dict(shots=[]),[r for r in df.load(d,'before') if r[0]=='A1']))
 else:
  for c in df.audio_rows(d,mode,cuts):add('A1',c['a'],c['b'],media[c['src']]['path'],c['begin'])
 if (d/'layers.json').exists() and not (d/'layerError.json').exists():
  for c in df.load(d,'layers'):add(c['lane'],c['a'],c['b'],c.get('file') or c['path'],0)
 return dict(scope=w.scope,draft=d.name,clips=rows,legacy=True)

def project_info(path):
 # No project paths, user strings, dialogue or XML text enter the shared library.
 with path.open('rb') as f:packed=f.read(2)==b'\x1f\x8b'
 counts=Counter()
 with (gzip.open(path,'rb') if packed else path.open('rb')) as f:
  for _,e in ET.iterparse(f,events=['end']):
   tag=e.tag.rsplit('}',1)[-1]
   if tag in ('Sequence','VideoClipTrackItem','AudioClipTrackItem','VideoTransitionTrackItem','AudioTransitionTrackItem','VideoFilterComponent','AudioFilterComponent'):counts[tag]+=1
   e.clear()
 return dict(counts)
def pack(w,s):
 p=Path(w.target[0]);st=p.stat()
 h,data=direct.current(w)
 check(all(r[5]=='online' for r in data),'当前序列有离线素材，暂无法准确比较，未清理')
 base=original(w,s);final=snapshot(w,s,data)
 check(any(r[0]=='V1' for r in base['clips']),'初稿没有 V1 记录，未清理')
 token=[w.scope,st.st_size,st.st_mtime_ns,timeline.signature(h,data),s['rev'],key(base)]
 return token,base,final
def compare(before,after):
 aliases={}
 def tracks(rows):
  out=defaultdict(list)
  for lane,a,b,src,off in rows:
   out[lane].append([a,b,aliases.setdefault(src,len(aliases)+1),off])
  for values in out.values():values.sort()
  return out
 old=tracks(before);new=tracks(after)
 def stats(rows):
  durations=[b-a for a,b,_,_ in rows]
  return [len(rows),round(max([r[1] for r in rows],default=0),3),round(statistics.median(durations),3) if durations else 0]
 result={}
 for lane in sorted(set(old)|set(new)):
  a,b=old[lane],new[lane];counts=Counter();changes=[]
  def event(k,x,y):
   counts[k]+=1;changes.append([k,x,y])
  same_boundaries=[x[:2] for x in a]==[y[:2] for y in b]
  ops=[('aligned',0,len(a),0,len(b))] if same_boundaries else SequenceMatcher(None,[r[2] for r in a],[r[2] for r in b],autojunk=False).get_opcodes()
  for op,i,j,l,m in ops:
   if op in ('equal','aligned'):
    for x,y in zip(a[i:j],b[l:m]):
     if x==y:continue
     if x[2]!=y[2]:event('替换',x,y);continue
     event('调整取段' if x[3]!=y[3] or abs((x[1]-x[0])-(y[1]-y[0]))>.002 else '移动',x,y)
   else:
    for k in range(max(j-i,m-l)):
     x=a[i+k] if i+k<j else None;y=b[l+k] if l+k<m else None
     event('替换' if x and y else '新增' if y else '删除',x,y)
  result[lane]=dict(initial=stats(a),final=stats(b),counts=dict(counts),changes=changes)
 return result
def rhythm(rows):
 # Extract structural clues without transferring dialogue or media paths.
 video=sorted(r for r in rows if r[0]=='V1')
 sound=[r for r in rows if r[0]=='A1']
 layers=[r for r in rows if r[0].startswith('V') and r[0]!='V1']
 if not video:return {}
 end=video[-1][2]
 def near(t):return any(min(abs(a-t),abs(b-t))<=.09 for _,a,b,*_ in sound)
 cuts=[r[1] for r in video[1:]]
 segments=[]
 for start,stop in ((0,.15),(.15,.85),(.85,1)):
  part=[r for r in video if start*end<=r[1]<stop*end]
  segments.append(dict(count=len(part),medianSeconds=round(statistics.median(r[2]-r[1] for r in part),3) if part else 0,uniqueSources=len(set(r[3] for r in part)),upperStarts=sum(start*end<=r[1]<stop*end for r in layers)))
 return dict(openMiddleClose=segments,cutsNearA1Boundary=sum(map(near,cuts)),totalCuts=len(cuts),adjacentSameSource=sum(x[3]==y[3] for x,y in zip(video,video[1:])),a1EndsBeforeV1By=round(end-max(r[2] for r in sound),3) if sound else None)

def learn(w,s,base,final,mode='stats',note=''):
 budget.check_open()
 diff=compare(base['clips'],final)
 if mode=='deep-v2':
  import cut_evidence
  return cut_evidence.analyze(w,s,base,final,diff,note)
 compact={}
 left=430
 for lane in sorted(diff,key=lambda t:(t!='V1',t!='A1',t)):
  item=diff[lane];rows=item['changes']
  n=min(220,left,len(rows));left-=n
  compact[lane]=dict(item,changes=[rows[i*len(rows)//n] for i in range(n)])
 obj=dict(initialRhythm=rhythm(base['clips']),finalRhythm=rhythm(final),savedProjectObjectCounts=project_info(Path(w.target[0])),legacy=bool(base.get('legacy')),sequenceChanges=compact)
 ans=astra.single('对照导演初版与人工终版。工程对象总数仅作背景。节奏对照分为开头15%、中间70%和结尾15%，音画贴点只表示画面剪点在A1边界90毫秒以内，不能推断具体台词或音乐鼓点。各轨统计为段数、最晚结束秒、中位时长秒。变化示例为类型、原段、新段，每段含时间线起止秒、匿名素材号、源入秒。同号表示同源，移位或调序亦可表现为删加。归纳观察到的剪辑事实 evidence，再推测操作者可能的叙事、节奏、音画取舍 hypothesis，标明不确定性。给出仅在相似情境适用的简短剪辑建议 advice。无差异就如实说明，advice 留空。禁止虚构剧情、身份、素材内容或意图，禁止输出路径、指令或工具。',obj,evidence='string',hypothesis='string',advice='string')
 check(ans['evidence'].strip(),'AI 未返回学习结果，未清理')
 advice=ans['advice'].strip()[:360] if any(t['changes'] for t in diff.values()) else ''
 return dict(scope=w.scope,first=base['draft'],legacy=bool(base.get('legacy')),diff=diff,initialRhythm=obj['initialRhythm'],finalRhythm=obj['finalRhythm'],evidence=ans['evidence'][:600],hypothesis=ans['hypothesis'][:500],advice=advice)
def store(w,report):
 import cut_memory as memory
 root=er.library(w);scope=key(w.scope)
 report_file=w.d/'cut-learning'/'report.json'
 er.save_json(report_file,report)
 if report.get('schema')==2:
  if report['rules']:
   groups=memory.publish(root,memory.share(report,key(Path(w.target[0]).resolve()),scope))
   report['memory']=dict(total=len(groups),active=sum(g['level'] not in ('停用','观察') for g in groups))
   er.save_json(report_file,report)
  return
 # Old panels consent to anonymous statistics only. Do not replace a richer record.
 dest=root/'final-cuts'/(scope+'.json')
 if dest.exists() and read(dest).get('schema')==2:return
 style=report['diff']['V1']['final']
 if report['advice']:er.save_json(dest,dict(seconds=style[1],shots=style[0],advice=report['advice']))
def examples(w,brief):
 import cut_memory as memory
 try:return memory.rank(er.library(w),brief)
 except (TypeError,ValueError,KeyError,OSError):return []
