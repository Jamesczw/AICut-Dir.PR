"""Incremental edits on the active Premiere timeline. No full-track jobs."""
from pathlib import Path
import json,math,re,tempfile
import astra,direct,studio,shot_media,timeline,director_gate
from workflow import check
from clockrate import fps,rate,dims

def lane_for(h,occupied,a,b):
 return direct.allocate(h,occupied,'V',a,b)

def active(w,s,x):
 h,data=direct.current(w,allow_empty=True)
 check(x.get('snapshot')==shot_media.v1_key(data),'V1 已改变，请刷新镜头后再操作')
 if not s.get('directorDraft'):return h,data
 record=json.loads((w.d/'director-native.json').read_text('utf8'))
 check(record['scope']==w.scope and record['draft']==s['directorDraft'],'当前序列没有对应的导演初版')
 return h,data

def media(s,key):
 u=s['library'][key];p=Path(u['path'])
 check(p.is_file() and key==studio.media_key(p),'素材已移动或内容发生变化，请重新检索')
 return p,u

def spec(s,key,off,n):
 p,u=media(s,key)
 check(type(off)==int and off>=0 and n>0 and (off+n<=round(u['seconds']*fps()) if u['seconds'] else off==0),'入点或出点超出原片可用范围')
 return p,off,'video' if u['seconds'] else 'still'

def write(w,s,h,data,jobs,pointer=None):
 # Native subclips on new hosts. Older CEP hosts use frame-exact, silent copies.
 native=any(t.startswith('PATCH1:') for t in h)
 rows=[]
 for lane,a,b,key,offset,j in jobs:
  p,off,kind=spec(s,key,offset,b-a)
  if native:rows.append((lane,a,b,p,off,kind,j))
  else:
   check(b-a<=fps()*300,'旧版桥接只支持五分钟以内的镜头，请重启 Premiere')
   dest=studio.folder(w)/(('S%02d_'%j if j else '')+studio.uid()+'.mp4')
   check(s['library'][key].get('role')!='overlay','透明包装需先重开面板加载原片桥接')
   studio.render(w,p,off/fps(),b-a,dest);shot_media.verify_clip(w,dest,b-a)
   studio.generated(w,dest);rows.append((lane,a,b,dest))
 now,live=direct.current(w,allow_empty=True)
 check(timeline.signature(now,live)==timeline.signature(h,data) and studio.read(w)['rev']==s['rev'],'时间轴或分镜已改变，未写入。请刷新后重试')
 if pointer is not None:check(playhead(now)==pointer,'播放头已移动，请在新的位置重新采用')
 for _,_,_,key,_,_ in jobs:media(s,key)
 msg=direct.put(w,h,rows,data,position=pointer)
 if native and s.get('directorDraft') and (w.d/'director-native.json').is_file():
  import edit_recipe as er
  path=w.d/'director-native.json'
  record=json.loads(path.read_text('utf8'))
  for lane,a,b,p,off,kind,j in rows:
   r=next(r for r in w.clips if r[0]==lane and direct.frames(r)==(a,b))
   record['links'][lane+':'+r[7]]=dict(path=r[6],inTime=off/fps(),readTime=float(r[4]))
  er.save_json(path,record)
 return msg,rows

def playhead(h):return round(float(h[3])*fps())

def shot_slot(s,i,data):
 try:return shot_media.slot(s,i,data)
 except ValueError:
  # A manual split elsewhere must not block an unchanged, identifiable clip.
  c=s['shots'][i]
  expected=(c.get('start'),c.get('end'))
  for r in data:
   if r[0]!='V1' or r[5]!='online' or direct.frames(r)!=expected:continue
   if Path(r[6]) in [Path(c.get('placed') or ''),Path(s['library'].get(c.get('pick'),{}).get('path') or '')]:return expected
  raise

def actual(w,s,i,data):
 c=s['shots'][i]
 a,b=shot_slot(s,i,data)
 r=next((r for r in data if r[0]=='V1' and direct.frames(r)==(a,b)),None)
 key=c.get('pick');u=s['library'].get(key,{})
 offset=round(c.get('offset',0)*fps())
 if r:
  # A native re-trim is authoritative. An unrelated manual replacement is displayed by name.
  if r[6] and Path(r[6])==Path(u.get('path') or ''):offset=round(direct.source_in(w,r)*fps()) if u.get('seconds') else 0
  elif not c.get('placed') or Path(r[6])!=Path(c['placed']):
   key=next((k for k in c['options'] if Path(s['library'][k]['path'])==Path(r[6])),None)
   offset=round(direct.source_in(w,r)*fps()) if key else 0
 else:key=None;offset=0
 return dict(a=a,b=b,key=key,offset=offset,name=(s['library'][key].get('label') or Path(s['library'][key]['path']).name) if key else (r[3] if r else '空画面'))

def queue(w):
 path=w.d/'partial-results.json'
 return json.loads(path.read_text('utf8')) if path.is_file() else {}

def run_batch(w,h,data,group,items,s=None,initial=None,notify=None):
 import edit_recipe as er
 ledger=queue(w);failed=list(initial or []);done=[];halt=''
 key=shot_media.v1_key(data)
 for pos,item in enumerate(items,1):
  if notify:notify(pos,item['name'])
  a,b=item['a'],item['b'];lane=item['lane'];row=None
  try:
   if halt:raise ValueError(halt)
   if group=='补充素材':
    row=next(r for r in s['supplements']['items'] if r['id']==item['id'])
    if row['placed']:continue
    src=Path(s['library'][item['id']]['path'])
    check(not any(r[0].startswith('V') and direct.frames(r)==(a,b) and r[6] and Path(r[6]).is_file() and Path(r[6]).samefile(src) for r in data),'此位置已有同一素材，已跳过')
    lane=lane_for(h,[(r[0],*direct.frames(r)) for r in data],a,b)
    check(lane,'请添加或解锁上层视频轨')
    item['lane']=lane
    write(w,s,h,data,[(lane,a,b,item['id'],item['off'],0)])
    row['placed'].append([lane,a,b]);row.pop('failure',None)
   else:
    if group=='音频库':
     import sound
     lane=sound.free_audio(h,data,a,b)
     check(lane,'请添加或解锁上层音轨')
     item['lane']=lane
     if not item.get('file'):sound.prepare_audio(w,item)
    if item.get('conversion'):
     import sound
     sound.retry_conversion(w,item)
    if group!='音频库':
     check(re.fullmatch('[VA][1-9][0-9]*',lane) and int(lane[1:])>=2,'附加轨编号无效')
     lane=direct.free_lane(h,data,lane[0],a,b,int(lane[1:]))
     item['lane']=lane
    p=Path(item['file'])
    check(re.fullmatch('[VA][1-9][0-9]*',lane) and int(lane[1:])>=2 and 0<=a<b,'附加轨区间无效')
    check(p.is_file() and studio.media_key(p)==item['stamp'],'文件不可用或已变化')
    if group=='导演分轨':
     import layers
     layers.preflight(h,data,[item],max(direct.frames(r)[1] for r in data if r[0]=='V1'))
    direct.put(w,h,[(lane,a,b,p)],data)
   h=w.clipHeader;data=list(w.clips);done.append(item)
  except Exception as exc:
   reason=str(exc)[:180] or type(exc).__name__
   if not halt:
    try:
     now,live=direct.current(w,allow_empty=True)
     if timeline.signature(now,live)!=timeline.signature(h,data):halt='序列已变化，请刷新后核对'
    except Exception:halt='连接中断，请重连并核对序列'
    if halt:reason+=' · 结果待核对，禁止自动重放';item['uncertain']=True
   item['failure']=reason;failed.append(item)
   if row is not None:row['failure']=reason
 ledger[group]=dict(scope=w.scope,v1=key,failed=failed,done=len(done))
 er.save_json(w.d/'partial-results.json',ledger)
 msg=f'{group} 成功 {len(done)} 段，未完成 {len(failed)} 段'
 if failed:msg+=' · '+failed[0]['name']+' '+failed[0]['failure']+' · 详见补充素材'
 return len(done),msg

def pending(w,s,data):
 ledger=queue(w)
 extra=s.get('supplements',{})
 if '补充素材' not in ledger and '素材已移动' in extra.get('summary',''):
  todo=[]
  for row in extra.get('items',[]):
   if row.get('placed') or not row.get('frames'):continue
   label=row.get('status','').split(' · ')[0]
   i=next((i for i,c in enumerate(s['shots']) if c['id']==label),None)
   if i is None:continue
   try:v=actual(w,s,i,data)
   except (KeyError,ValueError,IndexError):continue
   if not v['key'] or row['frames']>v['b']-v['a']:continue
   todo.append(dict(name=row['name'],id=row['id'],a=v['a'],b=v['a']+row['frames'],off=row['sourceIn'],lane='待分配',failure=label+' 旧版路径识别失败'))
  if todo:ledger['补充素材']=dict(scope=w.scope,v1=shot_media.v1_key(data),failed=todo)
 return ledger

def retry(w,s,x,h,data):
 group=x['group'];record=pending(w,s,data).get(group)
 check(record and record['scope']==w.scope and record['v1']==shot_media.v1_key(data),'主剪已变化，请重新选择落点')
 todo=[r for r in record['failed'] if not r.get('uncertain')]
 check(todo,'没有可以安全重试的片段')
 n,msg=run_batch(w,h,data,group,todo,s,initial=[r for r in record['failed'] if r.get('uncertain')])
 if group=='音频库':
  import sound,sound_design
  folder,bank=sound.get(w)
  for t in todo:
   if t.get('file') and any(v[6]==t['file'] for v in w.clips):
    u=next((u for u in bank['items'] if u.get('sourceKey')==t['sourceKey']),None)
    if u:sound_design.remember(u,t)
  bank['rev']+=1;sound.save(folder,bank)
 if group=='补充素材':
  extra=s['supplements']
  extra['summary']=f"已检索到 {len(extra['items'])} 个素材，累计采用 {sum(len(r['placed']) for r in extra['items'])} 段 · "+msg
 studio.save(w,s)
 return studio.view(w,s,msg)

def decorate(w,s,out,tracks):
 out['partialResults']=[dict(group=g,errors=[r['name']+' · '+r['lane']+' '+str(r['a'])+'帧 · '+r['failure'] for r in v['failed']],retry=any(not r.get('uncertain') for r in v['failed'])) for g,v in pending(w,s,tracks).items() if v['failed'] and v['scope']==w.scope]
 extra=s.get('supplements',{})
 out['supplementItems']=[]
 for row in extra.get('items',[]):
  u=s['library'].get(row['id'])
  asset=(w.register(u['path']) or {}) if u else {}
  out['supplementItems'].append(dict(asset,**row))
 out.pop('supplements',None)
 out['supplementFolder']=extra.get('folder','')
 out['supplementSummary']=extra.get('summary','')
 if not s.get('directorDraft') and not any(r[0]=='V1' for r in tracks):return
 out['nativePatch']=any(t.startswith('PATCH1:') for t in (getattr(w,'clipHeader',None) or []))
 for i,c in enumerate(out['shots']):
  try:c['live']=actual(w,s,i,tracks)
  except ValueError as exc:c['placementError']=str(exc)

def trim(w,s,x,h,data):
 i=x['index'];c=s['shots'][i];key=x.get('key')
 check(c['id']==x.get('shot') and h[11]=='free','请选择正确镜号并解锁 V1')
 if x.get('path'):
  p=studio.localpath(x['path'])
  check(p.is_file() and p.suffix.lower() in studio.MEDIA,'请填写本地视频或图片的完整文件路径')
  key=studio.add(w,s,p)
 else:check(key in c['options'] or key in [r['id'] for r in s.get('supplements',{}).get('items',[]) if not r.get('error')],'素材不在候选中')
 a,b=shot_slot(s,i,data)
 if x.get('aiSignature'):
  check(timeline.signature(h,data)==x['aiSignature'],'分析后轨道有变化，未写入，请重新分析')
  check([direct.frames(r) for r in data if r[0]=='V1' and direct.frames(r)[0]<b and direct.frames(r)[1]>a]==[(a,b)],'目标已分割或重叠，未写入')
 off=x['sourceIn'];end=x['sourceOut']
 check(type(end)==type(off)==int and end-off==b-a,'请保持镜头时长，避免改动邻镜')
 msg,rows=write(w,s,h,data,[('V1',a,b,key,off,i+1)])
 c['options']=list(dict.fromkeys([key,*c['options']]))
 studio.choose(s,c,key)
 c.update(start=a,end=b,dur=(b-a)/fps(),offset=off/fps(),appliedKey=key,placed=str(rows[0][3]),sourceNote='人工调整 · '+Path(s['library'][key]['path']).name)
 c['revisionMethod']='AI调整' if x.get('aiSignature') else '人工剪点'
 studio.save(w,s)
 return studio.view(w,s,msg+' · '+c['id']+' 已回读，其他镜头及音轨保持不变')

def append(w,s,x,h,data):
 row=next((r for r in s.get('supplements',{}).get('items',[]) if r['id']==x.get('key') and not r.get('error')),None)
 check(row,'请重新选择补充素材')
 n=x['frames'];off=x['sourceIn']
 check(type(n)==int and 0<n<=math.ceil(300*fps()),'单次采用时长需在 1 帧到 5 分钟之间')
 a=playhead(h);b=a+n
 lane=lane_for(h,[(r[0],*direct.frames(r)) for r in data],a,b)
 check(a>=0 and lane,'该区间上方无可用轨道，请在 Premiere 添加或解锁视频轨后再采用')
 msg,_=write(w,s,h,data,[(lane,a,b,row['id'],off,0)],a)
 row.setdefault('placed',[]).append([lane,a,b]);row.pop('failure',None)
 ledger=queue(w)
 if '补充素材' in ledger:
  import edit_recipe as er
  record=ledger['补充素材'];record['failed']=[r for r in record['failed'] if r['id']!=row['id']]
  er.save_json(w.d/'partial-results.json',ledger)
 studio.save(w,s)
 return studio.view(w,s,msg+' · '+lane+' 第 '+str(a)+' 帧，原轨保留')

def inspect_batch(w,s,context,batch,tmp,existing):
 import director_flow as df
 pictures=[];catalog=[];index={}
 for row in batch:
  if row.get('error'):continue
  try:
   p,u=media(s,row['id']);sec=u['seconds']
   times=[round(sec*t,3) for t in (.14,.5,.84)] if sec else [0]
   imgs=[df.frame(w,p,t) for t in times]
  except Exception as exc:
   row.update(error=str(exc)[:140],status='文件不可读');continue
  good=next((im for im in imgs if im is not None),None)
  if good is None:
   row.update(error='未能抽取画面',status='无法读取画面');continue
  label='M'+str(len(catalog)+1)
  index[label]=row
  pictures.append((label,[(im or good) for im in (imgs if sec else imgs*3)]))
  catalog.append([label,row['name'][:85],sec,times])
 if not pictures:return []
 current=[(r[0],[existing[r[0]]]) for r in context if r[0] in existing]
 boards=df.sheet(tmp,'new',pictures)
 if current:boards.extend(df.sheet(tmp,'live',current,cols=7))
 fields=dict(matches=df.array(asset='string',shot='string',sourceIn='number',confidence='number',reason='string'))
 result=astra.decide('为当前剪辑选补充画面。timeline 各列为镜号、时长秒、实际画面文件名、内容及台词。T 开头的镜号是手动修改过的当前序列，按同号截图判断，M 开头是新素材。assets 各列为素材编号、文件名、秒数、采样秒。按图中动作主体、场景和台词挑选能改善该镜的补画面，优先补空镜。排除重复画面、文字包装、无关或冲突内容。每素材、每镜最多一次。仅返回有把握的匹配，confidence 在 0 到 1，sourceIn 是源入秒，reason 说明依据。不匹配时返回空数组。',[dict(timeline=context,assets=catalog)],fields,boards)[0]
 return [(index[m['asset']],m) for m in result['matches'] if m['asset'] in index]

def supplement(w,s,x,h,data):
 import budget
 budget.check_open()
 studio.progress='正在本地检索补充素材…'
 files=list(studio.scan(x['folder'],w))
 slots={};context=[];items=[];batch=[]
 existing={}
 index={}
 for i,c in enumerate(s['shots']):
  try:v=actual(w,s,i,data)
  except ValueError:continue
  index[v['a'],v['b']]=(c,v)
 for i,r in enumerate(r for r in data if r[0]=='V1'):
  a,b=direct.frames(r);c,v=index.get((a,b),({},None))
  if r[5]!='online':continue
  if v and v['key']:
   label=c['id']
   brief=(c.get('desc','')+' '+(c.get('line') or c.get('voice') or c.get('original',''))+' '+c.get('why',''))[:195]
  else:
   if not files or not r[6]:continue
   import director_flow as df
   label='T'+str(i+1);brief='人工调整'
   try:
    p=studio.localpath(r[6])
    if p.suffix.lower() not in studio.MEDIA:continue
    t=0 if p.suffix.lower() in ('.png','.jpg','.jpeg','.webp') else direct.source_in(w,r)+(b-a)*.5/fps()
    image=df.frame(w,p,t)
    if image is None:continue
   except (ValueError,OSError):continue
   existing[label]=image
   v=dict(a=a,b=b,name=p.name)
  slots[label]=v
  context.append([label,round((b-a)/fps(),3),v['name'][:52],brief])
 used={str(Path(r[6])).casefold() for r in data if r[0].startswith('V') and r[6]}
 linked=[Path(r[6]) for r in data if r[0].startswith('V') and r[6] and Path(r[6]).parent==w.d/'media-links' and Path(r[6]).is_file()]
 for i,p in enumerate(files):
  studio.progress=f'本地检查 {i+1}/{len(files)} · {p.name}'
  row=dict(id='',name=p.name,folder=p.parent.name,status='未匹配',placed=[])
  items.append(row)
  try:
   key=studio.add(w,s,p);u=s['library'][key];duration=u['seconds']
   row.update(id=key,seconds=duration)
   role=studio.visual_role(w,p,key,duration);u['role']=role
   if role=='overlay':row['status']='包装素材 · 仅手动采用'
   elif str(p).casefold() in used or any(f.samefile(p) for f in linked):row['status']='序列已使用 · 可手动选段'
   else:batch.append(row)
  except (OSError,ValueError) as e:row.update(error=str(e)[:100],status='文件不可读')
 extra=s['supplements']=dict(folder=x['folder'],items=items)
 matches=[];issue='';n=0;no_room=0
 try:
  if batch and not context:raise ValueError('当前 V1 与原分镜无法逐镜对应，仍可在播放头手动采用')
  with tempfile.TemporaryDirectory(prefix='ac-supplement-') as tmp:
   for i in range(0,len(batch),24):
    studio.progress=f'Agent 正在匹配补充画面 {i+1}–{min(i+24,len(batch))}/{len(batch)}'
    for start in range(0,len(context),180):
     import contexts
     contexts.verify(w)
     matches+=inspect_batch(w,s,context[start:start+180],batch[i:i+24],Path(tmp),existing)
  occupied=[(r[0],*direct.frames(r)) for r in data]
  seen=set();jobs=[];chosen=[]
  for row,m in sorted(matches,key=lambda pair:-pair[1]['confidence']):
   v=slots.get(m['shot'])
   if not v or row['id'] in seen or m['shot'] in seen or not .8<=m['confidence']<=1:continue
   a,b=v['a'],v['b'];sec=row['seconds'];length=min(b-a,round(sec*fps()) if sec else b-a)
   if length<max(2,round(.32*fps())) or not math.isfinite(m['sourceIn']):continue
   off=max(0,min(round(sec*fps())-length,round(m['sourceIn']*fps()))) if sec else 0
   lane=lane_for(h,occupied,a,a+length)
   row.update(status=m['shot']+' · '+m['reason'][:90],sourceIn=off,frames=length)
   seen.update([row['id'],m['shot']])
   if not lane:
    no_room+=1;lane='待分配'
   jobs.append((lane,a,a+length,row['id'],off,0));chosen.append(row);occupied.append((lane,a,a+length))
  tasks=[dict(lane=l,a=a,b=b,id=k,off=off,name=row['name']) for (l,a,b,k,off,_),row in zip(jobs,chosen)]
  n,msg=run_batch(w,h,data,'补充素材',tasks,s)
  if n<len(tasks):issue=msg
 except Exception as e:
  issue='未完成自动铺排，请核对序列后再采用。'+str(e)[:190]
 summary=f'已检索到 {len(items)} 个素材，自动铺排 {n} 段'
 if no_room:summary+=f'，{no_room} 段缺少上层空轨'
 notice=issue or (summary if no_room else '' if n else f'已检索到 {len(items)} 个素材，并无适合当前序列的镜头。可在下方手动采用。')
 extra['summary']=summary+(' · '+issue if issue else '')
 studio.save(w,s)
 return dict(studio.view(w,s,extra['summary']),supplementNotice=notice)

def handle(w,s,x):
 h,data=active(w,s,x)
 return {'retryPartial':retry,'supplement':supplement,'appendAt':append,'trimShot':trim}[x['op']](w,s,x,h,data)
