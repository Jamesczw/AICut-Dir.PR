"""Reviewed edit decisions and local, data-only rhythm profiles."""
import json,hashlib,statistics,uuid,wave,math,re
from pathlib import Path
from clockrate import fps,dims,samples
from workflow import check
import studio,direct,sound

def library(w):
 return w.tools.parent/'.director-projects'/'edit-recipes'
def digest(s):
 src=Path(s.get('source') or '.')
 if src.suffix.lower() not in ('.xlsx','.csv','.txt','.md','.docx','.pdf') or not src.is_file():return ''
 return hashlib.sha256(src.read_bytes()).hexdigest()
def save_json(f,obj):
 f.parent.mkdir(parents=True,exist_ok=True)
 tmp=f.with_suffix('.'+uuid.uuid4().hex+'.tmp')
 tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8');tmp.replace(f)
def store_reference(w,s,name,rows,speed,size):
 key=digest(s);check(key,'需要原始脚本')
 save_json(library(w)/(key+'.json'),dict(script=key,name=name,rows=rows,fps=speed,size=size))
def reference(w,s):
 key=digest(s);f=library(w)/(key+'.json')
 if not key or not f.exists():return None
 ref=json.loads(f.read_text('utf8'))
 check(ref['script']==key,'参考脚本校验失败')
 return ref
def profiles(w):
 saved=[json.loads(f.read_text('utf8')) for f in sorted((library(w)/'profiles').glob('*.json'),key=lambda f:f.stat().st_mtime,reverse=True)[:40]]
 if not any(z.get('name')=='展会招商 · 对话与现场混剪' for z in saved):
  saved.append(dict(id='expo-dialogue',name='展会招商 · 对话与现场混剪',median=2.52,long=4.16,note='问答保留动作，长旁白下分切展馆、商品与交流特写。地点词出现再切外景，品牌定版独留原声。'))
 return saved
def info(w,s):
 ref=reference(w,s)
 return dict(referenceName=ref['name'] if ref else '',rhythms=profiles(w))
def learn(w,h,data,name,note):
 name=name.strip()[:48];check(name,'请填写经验名称')
 clips=[direct.frames(r) for r in data if r[0]=='V1' and r[5]=='online']
 check(clips and len(clips)==sum(r[0]=='V1' for r in data),'V1 为空或存在离线素材')
 lengths=sorted((b-a)/fps() for a,b in clips)
 profile=dict(id=uuid.uuid4().hex,name=name,note=note.strip()[:700],count=len(clips),
  median=round(statistics.median(lengths),3),long=round(lengths[int((len(lengths)-1)*.9)],3),
  cuts=[round((b-a)/fps(),3) for a,b in clips],tracks={t:sum(r[0]==t for r in data) for t in sorted(set(r[0] for r in data))})
 save_json(library(w)/'profiles'/(profile['id']+'.json'),profile)
 return profile

def restore(w,s,ref):
 check(ref and ref['fps']==fps() and ref['size']==list(dims()),'请检查参考版本、序列尺寸与帧率')
 check(not s.get('relayJobs') and not s.get('bindings'),'请先归档回传任务和角色绑定，避免镜号变化后错绑')
 tracks={};shots=[];report=[];sources=[]
 for row in ref['rows']:
  t,a,b,f=[row[k] for k in ('track','start','end','file')]
  path=studio.localpath(f);check(path.is_file() and studio.media_key(path)==row['key'],'素材版本变化 '+path.name)
  check(t in ('V1','A1','V2','V3') and isinstance(a,int) and isinstance(b,int) and 0<=a<b,'无效剪点')
  lane=tracks.setdefault(t,[]);last=lane[-1][2] if lane else 0
  check(a==last if t=='V1' else a>=last,'镜头断开或同轨重叠 '+t)
  lane.append((t,a,b,path))
  if t=='V1':
   k=row['key'];label=row['group']+' '+row['label']
   s['library'][k]=dict(path=f,label=label,seconds=(b-a)/fps())
   c=studio.shot({'原句':row['line'],'画面描述':row['label']})
   c.update(id='S%02d'%(len(shots)+1),start=a,end=b,scriptFrame=a,dur=(b-a)/fps(),scriptSeconds=(b-a)/fps(),
     options=[k],pick=k,pinned=True,offset=0,sourceNote=f"{label} · {Path(row['source']).name} · 源 {row['sourceIn']:g}–{row['sourceOut']:g} 秒")
   shots.append(c)
   for src,l,r,old in sources:
    if row['source']==src and min(r,row['sourceOut'])-max(l,row['sourceIn'])>.039:
     report.append('保留已审复用区间 · '+old+' / '+label)
   sources.append((row['source'],row['sourceIn'],row['sourceOut'],label))
 check(shots and all(j[2]<=shots[-1]['end'] for lane in tracks.values() for j in lane),'参考轨道超出全片')
 s.update(shots=shots,targetFrames=shots[-1]['end'],referenceCut=ref['name'],castClips=[],audio=None)
 return tracks,report

def aligned_audio(w,src,a,b,off=0,allow_pad=False):
 n=samples(a,b)
 check(n>0 and src.is_file(),'音源不存在或时长为零')
 dest=studio.folder(w)/(studio.uid()+'.wav')
 out=sound.ff(w,'-ss',off,'-i',src,'-vn','-t',n/48000,'-ac',2,'-ar',48000,'-f','s16le','-')
 if out.returncode or not out.stdout:
  if allow_pad and not out.stdout:return None
  raise ValueError('无法读取音频 '+src.name)
 check(abs(n-len(out.stdout)//4)<=math.ceil(48000/fps()),'音源长度不足，请核实源入点和剪辑时长 '+src.name)
 with wave.open(str(dest),'wb') as z:
  z.setparams((2,2,48000,n,'NONE',''));z.writeframes(out.stdout[:n*4].ljust(n*4,b'\0'))
 studio.generated(w,dest)
 return dest

def plan_check(h,data,tracks):
 direct.video_bridge(h)
 if 'A1' in tracks:check('PCM1' in h,'请关闭并重开扩展以加载新版音频桥接')
 check(h[11]=='free','请先解锁 V1')
 for t,lane in tracks.items():
  if t=='A1':check(int(h[6])>=1 and h[10]=='free','请检查 A1 是否存在并解锁')
  if t.startswith('V'):check(int(h[7])>=int(t[1:]),'请先添加 '+t)
  if t in ('V2','V3'):
   for r in data:
    if r[0]!=t:continue
    a,b=direct.frames(r)
    check(not any(a<y and b>x and not ((a,b)==(x,y) and Path(r[6])==p and r[5]=='online') for _,x,y,p in lane),t+' 有重叠片段，请先核对')
def apply(w,h,data,s,tracks):
 plan_check(h,data,tracks)
 backup=studio.folder(w)/('before-cut-'+studio.uid()+'.json')
 save_json(backup,dict(state=studio.read(w),timeline=data,header=h))
 results=[]
 for t in ('V1','A1','V2','V3'):
  if t not in tracks:continue
  jobs=tracks[t]
  if t in ('V1','A1') and all(len(j)==4 for j in jobs):
   current=[(direct.frames(r),Path(r[6]),r[5]) for r in data if r[0]==t]
   if current==[((j[1],j[2]),j[3],'online') for j in jobs]:
    results.append(t+' 已一致');continue
  if t in ('V2','V3'):
   jobs=[j for j in jobs if not any(r[0]==t and direct.frames(r)==j[1:3] and Path(r[6])==j[3] for r in data)]
  if not jobs:continue
  try:
   direct.put(w,h,jobs,data,replace_lane=t if t in ('V1','A1') else None)
   h,data=direct.current(w)
   for track,a,b,f,*extra in jobs:
    check(any(r[0]==track and direct.frames(r)==(a,b) and r[5]=='online' and Path(r[6])==f for r in data),'剪点或素材回读不符')
  except Exception as err:raise ValueError('已验证 '+('、'.join(results) or '0 轨')+'。'+t+' 未完成，请检查时间轴。'+str(err)) from err
  results.append(t+' '+str(len(jobs))+' 段')
 s.update(sequence=h[5],sequenceProject=h[1]);studio.save(w,s)
 return '已回读 '+' · '.join(results)+' · '+studio.timeline_code(s['targetFrames'])


def audio_candidates(raw):
 root=studio.localpath(raw);found=[]
 for folder,dirs,names in __import__('os').walk(root):
  dirs[:]=[n for n in dirs if not n.startswith('.') and not (Path(folder)/n).lstat().st_file_attributes&1024]
  for n in names:
   f=Path(folder)/n
   if f.suffix.lower() in ('.wav','.mp3','.flac','.aac','.m4a','.ogg') or n=='配音剪辑点.csv':
    found.append(str(f))
 return sorted(found,key=lambda f:(not bool(re.search('配音剪辑点|纯净配音|旁白|对白|人声|配音',Path(f).name)),f))[:300]

def narration(w,s,value):
 import csv
 source=studio.localpath(value)
 check(source.is_file(),'请先指定配音或配音剪辑点 CSV')
 if source.suffix.lower()!='.csv':
  check(source.suffix.lower() in ('.wav','.mp3','.flac','.aac','.m4a','.ogg'),'请指定独立音频文件')
  duration=sound.ff(w,'-loglevel','info','-i',source,'-t','0.05','-f','null','-')
  m=re.search(rb'Duration: (\d+):(\d+):([\d.]+)',duration.stderr)
  check(m,'配音长度不可用')
  b=round((int(m[1])*3600+int(m[2])*60+float(m[3]))*fps())
  studio.validate_duration(s,b)
  return [('A1',0,b,aligned_audio(w,source,0,b))],[source.name+' · 以实测配音长度为准']
 root=studio.localpath(s['sourceFolder'])
 check(source.stat().st_size<2000000,'剪辑表过大')
 with source.open(encoding='utf-8-sig') as file:rows=list(csv.DictReader(file))
 check(0<len(rows)<=500 and all(k in rows[0] for k in ['来源','源入秒','源出秒','试听入秒','试听出秒']),'CSV 需要来源、源入秒、源出秒、试听入秒、试听出秒')
 jobs=[];notes=[]
 for row in rows:
  src=studio.localpath(root/row['来源'])
  check(src.is_relative_to(root) and src.is_file(),'配音文件须在当前素材目录下')
  left,right,a,b=[float(row[k]) for k in ['源入秒','源出秒','试听入秒','试听出秒']]
  check(0<=left<right and 0<=a<b<=3600 and abs((right-left)-(b-a))<.04,'配音入出点不一致')
  start,end=round(a*fps()),round(b*fps())
  check(start==(jobs[-1][2] if jobs else 0) and end>start,'配音表请按时间连续排列')
  jobs.append(('A1',start,end,aligned_audio(w,src,start,end,left,True)))
  check(jobs[-1][3] is not None,'无法读取配音 '+src.name)
  notes.append(f'{src.name} · 源 {left:g}–{right:g} 秒')
 return jobs,notes

def split_montage(w,s,video,profile,notes):
 import copy,astra
 if not profile:return video
 check(not s.get('relayJobs') and not s.get('bindings'),'多镜拆分会重排镜号，请先处理角色绑定或回传任务')
 rows=[];out=[];used={c['pick'] for c in s['shots']}
 for c,job in zip(s['shots'],video,strict=True):
  _,a,b,f,off,kind=job
  if (c.get('pinned') or not re.search('混剪|组接|蒙太奇|快切|多镜',c['desc']) or (b-a)/fps()<=profile['long']):
   rows.append(c);out.append(job);continue
  pool=[k for k in c['options'] if k not in used and not s['library'][k].get('created') and k in c.get('centers',{})]
  desired=min(6,max(2,round((b-a)/fps()/profile['median'])))
  chosen=[c['pick']]
  while pool and len(chosen)<desired:
   probe=copy.deepcopy(c);probe.update(options=pool[:6],dur=(b-a)/fps()/desired)
   astra.match(w,dict(shots=[probe],library=s['library']),studio.index_dir(w))
   if not probe.get('pick'):break
   key=probe['pick'];pool.remove(key)
   u=s['library'][key];path=Path(u['path'])
   if not path.is_file() or studio.media_key(path)!=key or u['seconds']*fps()<5:continue
   chosen.append(key);used.add(key)
  if len(chosen)==1:
   notes.append(c['id']+' 缺少通过复核的补画面，仍为单镜');rows.append(c);out.append(job);continue
  parts=[]
  for j,key in enumerate(chosen):
   q=copy.deepcopy(c);q.update(pick=key,dur=(b-a)/fps()/len(chosen),offset=0)
   if j:
    q.update(original='',line='',voice='',title='',dialogSource='',dialogEdited=True,why='混剪补画面')
    for field in ('turns','reviewedScenes','sourceNote'):q.pop(field,None)
   parts.append(q)
  ranges=studio.layout(dict(shots=parts,library=s['library']),(b-a)/fps())
  for q,(x,y) in zip(parts,ranges):
   key=q['pick'];u=s['library'][key];n=y-x
   center=q['centers'].get(key,0)
   offset=max(0,min(round(center*fps()-n/2),math.floor(u['seconds']*fps()+.001)-n)) if u['seconds'] else 0
   q.update(start=a+x,end=a+y,scriptFrame=a+x,dur=n/fps(),scriptSeconds=n/fps(),offset=offset/fps())
   rows.append(q);out.append(('V1',a+x,a+y,Path(u['path']),offset,'video' if u['seconds'] else 'still'))
  notes.append(f"{c['id']} 混剪拆成 {len(parts)} 段")
 if len(rows)!=len(s['shots']):
  for i,c in enumerate(rows):c['id']=f'S{i+1:02d}'
  s['shots']=rows;s['castClips']=[]
 return out

def prepare(w,s,x,sig):
 mode=x['mode'];notes=[]
 if mode=='reference':
  ref=reference(w,s);tracks,notes=restore(w,s,ref)
  notes.insert(0,ref['name']+' · 沿用已审时长和源剪点，覆盖分镜列表。已备份的候选可查回。')
  notes.extend([f"{z['track']} · {z['label']} · {z['start']}–{z['end']} 帧 · 源 {z['sourceIn']:g}–{z['sourceOut']:g} 秒" for z in ref['rows']])
  return tracks,notes
 check(mode in ('sync','dub','picture'),'未知音频方式')
 if s.get('referenceCut'):
  check(mode!='sync','当前已审版引用的是无声分镜。请选择已审剪点或独立配音。')
 total=x['targetFrames'];studio.validate_duration(s,total)
 tracks={}
 if mode=='dub':
  tracks['A1'],notes=narration(w,s,x['voicePath'])
  total=tracks['A1'][-1][2]
  notes.insert(0,'改用配音实长，忽略手填目标，未变速。')
 profile=next((m for m in profiles(w) if m['id']==x.get('profile')),None)
 options={'pose':False}
 if mode=='dub':
  anchors=[c.get('scriptFrame') for c in s['shots']]
  if anchors and anchors[0]==0 and all(isinstance(a,int) for a in anchors) and all(b-a>=5 for a,b in zip(anchors,anchors[1:]+[total])):
   options['_voiceAnchors']=tuple(zip(anchors,anchors[1:]+[total]))
   notes.append('已锁定脚本标注的逐镜时间码')
  elif len(tracks['A1'])==len(s['shots']) and len(s['shots'])>1:
   options['_voiceAnchors']=tuple((a,b) for _,a,b,_ in tracks['A1'])
   notes.append('按配音表与分镜顺序逐段锁定，请核对台词顺序')
  else:notes.append('配音跨镜，仅锁总长。逐句位置仍需试听，不保证口型同步。')
 video,_=studio.cut(w,s,total/fps(),sig,options=options)
 video=split_montage(w,s,video,profile,notes)
 tracks['V1']=video
 seen={};audio=[]
 for c,(_,a,b,f,off,kind) in zip(s['shots'],video,strict=True):
  for lo,hi,label in seen.setdefault(f,[]):
   check(kind=='still' or min(hi,off+b-a)<=max(lo,off),f"{label} 和 {c['id']} 源画面重叠，请调整入点或换候选，未写入")
  seen[f].append((off,off+b-a,c['id']))
  focus=c.get('centers',{}).get(c['pick'])
  if focus is not None and not off<=round(focus*fps())<off+b-a:notes.append(c['id']+' 注意，候选关键帧在当前区间外')
  if (b-a)/fps()>max(6,profile['long'] if profile else 6):notes.append(c['id']+' 长镜头，请核实动作和补画面')
  notes.append(f"{c['id']} · {a}–{b} 帧 · {f.name} · 源 {off/fps():.2f}–{(off+b-a)/fps():.2f} 秒")
  if mode=='sync':
   wav=aligned_audio(w,f,a,b,off/fps(),True) if kind=='video' else None
   if wav:audio.append(('A1',a,b,wav))
   else:notes.append(c['id']+' 无可用同期声')
 if mode=='sync':
  check(audio,'没有可读取的同期声，请指定独立配音或仅铺画面')
  check(len(audio)==len(video),'部分镜头没有同期声，请改选独立配音或仅画面，避免误删已有音频')
  tracks['A1']=audio
 return tracks,notes

def check_ranges(jobs):
 seen={}
 for i,(_,a,b,f,off,kind) in enumerate(jobs,1):
  if kind!='video':continue
  for x,y,j in seen.setdefault(f,[]):
   check(min(off+b-a,y)<=max(off,x),f'第 {j}、{i} 镜重复使用同一源画面，请改入点或换素材')
  seen[f].append((off,off+b-a,i))
