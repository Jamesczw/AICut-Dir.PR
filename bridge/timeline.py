from clockrate import fps,samples,dims,rate
"""Read the actual V1 cuts and bind A1 generation to the reviewed timeline."""
import hashlib,json,re
from pathlib import Path
import direct
from workflow import check

def signature(h,tracks):
 state=[h[1],h[4:h.index('CUT2')] if 'CUT2' in h else h[4:],tracks]
 return hashlib.sha256(json.dumps(state,ensure_ascii=False).encode('utf8')).hexdigest()

def match(s,video):
 shots=s['shots'];n=len(shots)
 check(n,'请先解析脚本')
 check(video,'当前序列 V1 为空，请先完成视频粗剪，再生成旁白')
 check(all(r[5]=='online' for r in video),'V1 存在离线素材，请重新链接后再配音')
 cuts=[direct.frames(r) for r in video]
 check(all(0<=a<b for a,b in cuts) and all(a[1]<=b[0] for a,b in zip(cuts,cuts[1:])),'V1 剪点重叠或无效')
 ids={str(int(c['id'][1:])):i for i,c in enumerate(shots) if re.fullmatch(r'S\d+',c['id'])}
 labels=[]
 for r in video:
  m=re.match(r'^(S|AC\s+)(\d+)(?!\d)',r[3],re.I)
  labels.append((int(m[2])-1 if m[1].upper().startswith('AC') else ids.get(str(int(m[2])),-1)) if m else None)
 if None not in labels and sorted(set(labels))==list(range(n)):
  check(labels==sorted(labels),'V1 镜号顺序已变化，请核对脚本及剪点')
  groups=[]
  for j in range(n):
   ranges=[cut for label,cut in zip(labels,cuts) if label==j]
   check(all(l[1]==r[0] for l,r in zip(ranges,ranges[1:])),'同一镜号内有空隙，请先核对 V1')
   groups.append((ranges[0][0],ranges[-1][1]))
  return groups,'按 V1 镜号'
 check(len(video)==n,f'V1 有 {len(video)} 段，脚本有 {n} 镜，无法逐镜匹配。请先按脚本粗剪或给同镜片段标注相同的 S01、S02 等镜号')
 check(all(v is None or v==i for i,v in enumerate(labels)),'V1 片段编号与脚本不一致，请先核对镜号')
 return cuts,'按 V1 顺序逐镜匹配'

def read(w,s,mode,expected=None):
 h,data=direct.current(w,allow_empty=True,timeline=True)
 key=signature(h,data)
 if expected is not None:check(expected==key,'目标工程、V1 或 A1 已改变，请重新确认')
 video=[r for r in data if r[0]=='V1']
 info=dict(id=h[5],name=h[2],project=Path(h[1]).name,target=key,count=len(video),a1=sum(r[0]=='A1' for r in data))
 if mode=='cut':
  check(int(h[7])>0 and h[11]=='free','请先添加并解锁 V1')
 else:
  check(mode in ('voice','voiceFile'),'未知时间轴任务')
  check(video,'当前序列 V1 为空，请先在「视频粗剪」完成画面铺排')
  check(int(h[6])>=1 and h[10]=='free','请先添加并解锁 A1')
  info['first']=direct.frames(video[0])[0];info['last']=direct.frames(video[-1])[1]
  if mode=='voice':
   cuts,method=match(s,video)
   for c,(a,b) in zip(s['shots'],cuts):c.update(start=a,end=b,dur=(b-a)/fps())
   s.update(sequence=h[5],sequenceProject=h[1])
   info.update(method=method,shots=len(cuts))
 return h,data,info

def review_rows(w,stage):
 import studio,cast
 s=studio.read(w)
 shots=s['shots']
 if stage==1:
  return [[c['id'],c['original'],c['desc'],c['scale'],c['dur'],'',c['move'],c['title'],c['sfx']] for c in shots]
 if stage==3:
  check(all(c.get('pick') in s['library'] for c in shots),'请在视频粗剪中检查未匹配镜头')
  return [[c['id'],c['id'],c['desc'],s['library'][c['pick']]['path'],c['offset'],c['offset']+c['dur'],'本地',c.get('why',''),'','',''] for c in shots]
 if stage==5:
  h,data,info=read(w,s,'voice')
  return [[c['id'],'V1',direct.frames(r)[0]/fps(),direct.frames(r)[1]/fps(),r[6],direct.source_in(w,r),direct.source_in(w,r)+float(r[2])-float(r[1]),info['name']] for c in shots for r in data if r[0]=='V1' and c['start']<=direct.frames(r)[0]<c['end']]
 if stage==2:
  h,data,info=read(w,s,'voiceFile')
  audio=[r for r in data if r[0]=='A1']
  if not audio and s.get('directorMode')=='auto' and not cast.turns(s):return [['整片',0,s['targetFrames']/fps(),'','','纯画面或音乐，无需旁白']]
  check(audio,'请先完成 A1 配音')
  clips=s.get('castClips',[])
  if clips:
   lines=[t for t in cast.turns(s) if t['text'].strip()]
   check(len(lines)==len(clips) and all(any(direct.frames(r)==(c['start'],c['end']) and Path(r[6])==Path(c['path']) for r in audio) for c in clips),'A1 已变化，请重新核实配音')
   return [[c['shot'],c['start']/fps(),c['end']/fps(),t['text'],c['path'],t['note']] for c,t in zip(clips,lines)]
  return [['整片',r[1],r[2],'',r[6],'已有录音'] for r in audio]
