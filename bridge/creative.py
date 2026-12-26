"""Scoped plans for timing, directional transitions, dialogue cleanup and music."""
import math,json,tempfile,subprocess as sp,sys,time,secrets,wave,hashlib
from pathlib import Path
import numpy as np
import studio,direct,timeline,contexts,sound,astra
from workflow import check
from clockrate import fps,rate,samples,dims

plans={}
def worker(w,task,timeout=1200,**kw):
 r=sp.run([sys.executable,'-B',Path(__file__).with_name('analysis_worker.py').resolve(),w.tools],input=json.dumps(dict(task=task,**kw)).encode(),capture_output=True,timeout=timeout,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 lines=[l[10:] for l in r.stdout.splitlines() if l.startswith(b'AC_RESULT ')]
 check(not r.returncode and lines,'本地分析未完成 · '+r.stderr.decode('utf8','replace')[-320:])
 return json.loads(lines[-1])
def stamp(p):
 st=Path(p).stat();return (st.st_size,st.st_mtime_ns)
def beats(w,path):
 p=studio.localpath(path)
 check(p.is_file() and p.suffix.lower() in ('.wav','.mp3','.aac','.m4a','.flac','.ogg','.mp4','.mov'),'请选择本地参考音乐文件')
 k=hashlib.sha256((str(p)+str(stamp(p))).encode()).hexdigest()
 cache=studio.index_dir(w)/(k+'.beats.json')
 if cache.exists():return json.loads(cache.read_text())
 with tempfile.TemporaryDirectory() as t:
  pcm=Path(t)/'track.f32'
  studio.encode(w,'-i',p,'-vn','-t',900,'-ac',1,'-ar',22050,'-f','f32le',pcm)
  result=worker(w,'beats',pcm=str(pcm))
 cache.write_text(json.dumps(result),encoding='utf8')
 return result
def snap(plan,grid,tol,shots,library):
 check(1<=tol<=12,'卡点容差限 1–12 帧')
 bounds=[a for a,b in plan]+[plan[-1][1]]
 events=[(round(t*fps()),w) for t,w in zip(grid['times'],grid['weight'])]
 n=0
 for i in range(1,len(bounds)-1):
  prev,b,nxt=bounds[i-1:i+2]
  def fits(j,length):
   shot=shots[j];seconds=library[shot['pick']]['seconds']
   return length>=5 and (not seconds or length+(round(shot['offset']*fps()) if shot.get('pinned') else 0)<=math.floor(seconds*fps()+.001))
  candidates=[(abs(t-b)-weight*.7,t) for t,weight in events if abs(t-b)<=tol and fits(i-1,t-prev) and fits(i,nxt-t)]
  if candidates:bounds[i]=min(candidates)[1];n+=1
 return list(zip(bounds,bounds[1:])),n
def align(w,s,plan):
 pairs=[];ids=[];bounds=[]
 for c,(a,b) in zip(s['shots'],plan):
  u=s['library'][c['pick']];d=u['seconds'];limit=math.floor(d*fps()+.001)-(b-a)
  start=max(0,min(round(c['offset']*fps()),limit));hop=max(1,round(fps()*.16))
  pts=[start] if c.get('pinned') else sorted({i for i in (start-hop,start,start+hop) if 0<=i<=limit})
  bounds.append((u,pts,start,b-a))
 for i in range(len(plan)-1):
  def row(j,end):
   u,points,base,n=bounds[j];off=n if end else 0
   return dict(file=u['path'],points=[(p+off)/fps() for p in points],base=(base+off)/fps())
  if all(bounds[j][0]['seconds'] and bounds[j][1] and bounds[j][3]>=fps()*.2 for j in (i,i+1)):
   ids.append(i);pairs.append([row(i,True),row(i+1,False)])
 if not pairs:return ['没有相邻的可分析视频，保留原入点']
 results=worker(w,'vision',pairs=pairs,pose=True)
 # Keep each shot duration intact and never move a pinned source in-point.
 fixed={};report=[]
 for i,options in zip(ids,results):
  picked=None
  for o in options:
   a=round(o['out']*fps())-bounds[i][3];b=round(o['enter']*fps())
   if fixed.get(i,a)!=a:continue
   if a not in bounds[i][1] or b not in bounds[i+1][1]:continue
   picked=o;fixed.update({i:a,i+1:b});break
  if picked:
   reason=(str(picked['joints'])+' 个关节' if picked['joints'] else '未匹配人体，按光流与色彩')
   report.append(s['shots'][i]['id']+' → '+s['shots'][i+1]['id']+' · '+reason+' · '+picked['direction'])
 for i,t in fixed.items():
  if not s['shots'][i].get('pinned'):s['shots'][i]['offset']=t/fps()
 return report or ['未识别可靠接点，保留原入点']
def timing(w,s,plan,x):
 report=[]
 if x.get('beat'):
  studio.progress='正在提取节拍…';grid=beats(w,x['beat'])
  plan,count=snap(plan,grid,int(x['tolerance']),s['shots'],s['library'])
  if grid['seconds']<plan[-1][1]/fps():report.append('参考音乐短于全片，末尾保留原剪点')
  report.append(f"{grid['bpm']} BPM · {count} 个剪点对齐 · 全长不变，参考音乐不写入 A3")
 if x.get('pose'):
  studio.progress='正在分析相邻姿态与光流…';report.extend(align(w,s,plan))
 return plan,report

def output(w):
 p=w.d/'creative'/studio.uid();p.mkdir(parents=True);return p
def transition(w,h,data,x):
 v=[r for r in data if r[0]=='V1'];at=round(float(h[3])*fps())
 pair=next(((l,r) for l,r in zip(v,v[1:]) if direct.frames(l)[0]<=at<direct.frames(l)[1] and direct.frames(l)[1]==direct.frames(r)[0]),None)
 check(pair,'将播放头放在出镜片段内，且下一个 V1 镜头须与其相接')
 l,r=pair;end=direct.frames(l)[1];n=min(round(.22*fps()),end-direct.frames(l)[0],direct.frames(r)[1]-end)
 check(n>=3 and all(t[5]=='online' and Path(t[6]).is_file() for t in pair),'素材离线或镜头过短')
 def src(t,tail):return direct.source_in(w,t)+((end-direct.frames(t)[0])/fps() if tail else 0)
 items=[dict(file=t[6],points=[src(t,j==0)],base=src(t,j==0)) for j,t in enumerate(pair)]
 opts=worker(w,'vision',pairs=[items],pose=False)[0]
 way=opts[0]['direction'] if opts else '硬切'
 mode=x.get('way','自动')
 check(mode in ['自动','左','右','上','下'],'方向无效')
 if mode!='自动':way=mode
 if way=='硬切':return None,'光流没有稳定同向运动，建议保留硬切。也可手动选方向生成预览。'
 size=dims();W,H=size;d=output(w);p=d/'transition.mp4'
 check(W*H<=4096*2160,'转场支持至 4K')
 # Stream the frames through FFmpeg. The outer edges exactly follow the source motion.
 from PIL import Image,ImageFilter
 def decode(t,tail):
  f=Path(t[6]);image=not studio.length(w,f)
  cmd=['-loop','1'] if image else ['-ss',max(0,src(t,tail)-(n/fps() if tail else 0))]
  out=d/('left.rgb' if tail else 'right.rgb')
  studio.encode(w,*cmd,'-i',f,'-frames:v',n,'-vf',f'fps={rate()},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},tpad=stop_mode=clone:stop_duration=1','-pix_fmt','rgb24','-f','rawvideo',out)
  check(out.stat().st_size==W*H*3*n,'无法解码接点')
  return np.memmap(out,mode='r',dtype=np.uint8,shape=(n,H,W,3))
 left=decode(l,True);right=decode(r,False)
 axis=1 if way in ('左','右') else 0;sign=-1 if way in ('上','左') else 1
 raw=d/'blend.rgb'
 try:
  with raw.open('wb') as out:
   for i in range(2*n):
    q=i/(2*n-1);mix=q*q*(3-2*q);blur=math.sin(q*math.pi)**3
    def slide(img,z):
     # Cropped mirror edges, no wrap-around seam.
     m=round(z*sign*size[axis^1]*.48)
     k=np.arange(img.shape[axis])-m
     k=np.minimum(abs(k),img.shape[axis]*2-2-abs(k))
     return Image.fromarray(np.take(img,k,axis=axis))
    img=Image.blend(slide(left[min(i,n-1)],mix),slide(right[max(i-n,0)],mix-1),mix)
    out.write(img.filter(ImageFilter.GaussianBlur(blur*min(size)*.013)).tobytes())
  studio.encode(w,'-f','rawvideo','-s',f'{W}x{H}','-pix_fmt','rgb24','-r',rate(),'-i',raw,'-c:v','libx264','-crf',15,'-pix_fmt','yuv420p','-movflags','+faststart',p)
 finally:
  del left,right
  for f in d.glob('*.rgb'):f.unlink(missing_ok=True)
 a,b=end-n,end+n
 lane=direct.free_lane(h,data,'V',a,b)
 check(lane,'请为转场留出空闲上层视频轨')
 return (lane,a,b,p),f'{l[3]} → {r[3]} · 向{way} · {2*n} 帧 · {lane}。按源画面居中裁切，不包含原生调色与变速。'


def energy_choice(item,seconds,goal):
 shape=np.array(item['shape']);k=max(1,round(len(shape)*seconds/item['seconds']))
 options=[]
 for j in range(max(1,len(shape)-k+1)):
  energy=float(shape[j:j+k].mean());score=abs(energy-goal)
  options.append((score,round(min(max(0,item['seconds']-seconds),j*item['seconds']/len(shape)),3),round(energy,3)))
 return min(options)
def score_music(w,s,bank):
 video=w.meta['video'][0];items=bank['items']
 check(any(a['kind']=='music' for a in items),'请先上传音乐候选')
 check(not any(c.get('pinned') and c['kind']=='music' for c in bank['cues']),'已有手动锁定配乐，保留原选择，请先核对')
 check(video and video[0][1]==0,'请先完成从零开始的 V1')
 total=video[-1][2]
 bounds=[0]
 for _,a,b,_ in video[1:]:
  if a-bounds[-1]>=12*fps() and total-a>6*fps():bounds.append(a)
 bounds.append(total)
 shots=s['shots'];parts=[]
 for a,b in zip(bounds,bounds[1:]):
  text=[]
  for idx,(name,l,r,_) in enumerate(video):
   if l>=b or r<=a:continue
   c=shots[idx] if idx<len(shots) else {}
   text.append((c.get('desc','')+' '+c.get('line','')+' '+c.get('voice','')).strip()[:115] or name[:50])
  parts.append(dict(start=round(a/fps(),2),seconds=(b-a)/fps(),shots=text[:20]))
 moods=astra.chunks('设计全片各段情绪曲线，energy 为0.1到0.9的相对配乐能量，mood 限12字。信息密集时克制，号召处提升。',parts,dict(energy='number',mood='string'))
 result=[];choices=[];requests=[]
 for p,m in zip(parts,moods):
  e=max(.1,min(.9,m['energy']));pool=[]
  for idx,u in enumerate(items):
   if u['kind']!='music' or u['seconds']<p['seconds']-.01 or not Path(u['path']).is_file():continue
   cost,off,energy=energy_choice(u,p['seconds'],e)
   pool.append((cost,idx,off,energy))
  check(pool,f"请补充长度至少 {math.ceil(p['seconds'])} 秒的音乐")
  options=sorted(pool)[:10];choices.append(options)
  requests.append(dict(mood=m['mood'],target=e,options=[dict(index=j,name=items[idx]['name'],strength=v) for j,(_,idx,off,v) in enumerate(options)]))
 selected=astra.chunks('根据曲名、强度及段落情绪选择配乐，优先主旋律一致与情绪递进。choice 必须是本段 options 中 index。',requests,dict(choice='integer'))
 for a,b,request,opts,answer in zip(bounds,bounds[1:],requests,choices,selected):
  j=answer['choice'];check(0<=j<len(opts),'配乐选择越界')
  _,idx,off,_=opts[j];u=items[idx]
  cue=dict(kind='music',title=request['mood'][:24],a=a/fps(),b=b/fps(),energy=request['target'])
  sound.choose(cue,u,idx)
  cue.update(offset=off,fade=[.12,.26],gain=round(cue['gain']+4*(request['target']-.6),2))
  result.append(cue)
 return result

def speech(w,h,data,x):
 video=[r for r in data if r[0]=='V1'];audio=[r for r in data if r[0]=='A1']
 check(len(video)==1 and len(audio)<=1 and len(data)==len(video)+len(audio),'口播精剪适用于未包装的单段 V1，可配一段等长 A1。已有分轨内容时不会重排')
 l=video[0];a,b=direct.frames(l)
 check(a==0 and b/fps()<=1800 and (not audio or direct.frames(audio[0])==(a,b)),'口播需从零开始，A1 与 V1 对齐，单次不超过 30 分钟')
 check(h[10:12]==['free','free'] and int(h[6])>0 and all(r[5]=='online' for r in data),'请解锁 V1、A1 并检查素材在线状态')
 r=audio[0] if audio else l
 d=output(w);wav=d/'voice.wav'
 studio.encode(w,'-ss',direct.source_in(w,r),'-i',r[6],'-t',b/fps(),'-vn','-ac',1,'-ar',48000,'-c:a','pcm_s16le',wav)
 with wave.open(str(wav)) as f:
  check(abs(f.getnframes()-samples(0,b))<=4800,'音频与画面时长不一致，请检查变速或源入点')
  pcm=np.frombuffer(f.readframes(f.getnframes()),'<i2')
 n=len(pcm)//960
 levels=np.sqrt((pcm[:n*960].reshape(n,-1).astype('float32')**2).mean(1))
 threshold=min(420,max(45,float(np.percentile(levels,85))*.055))
 quiet=levels<threshold
 minimum=float(x.get('pause',.65));check(.35<=minimum<=4,'停顿阈值应在 0.35–4 秒')
 changes=np.flatnonzero(np.diff(np.r_[0,quiet.astype(int),0])).reshape(-1,2)
 spans=[]
 for i,j in changes:
  if (j-i)/50>=minimum:
   left=round((i/50+.12)*fps());right=round((j/50-.12)*fps())
   if right>left:spans.append([left,right,'长停顿'])
 if x.get('repeats'):
  job=d/'voice.json';job.write_text(json.dumps(dict(project=str(w.tools.parent/'project'),tracks=[[0,b/fps(),0,str(wav)]])),encoding='utf8')
  p=sp.run([sys.executable,'-B',Path(__file__).with_name('captions.py').resolve(),job],cwd=w.tools/'speech',capture_output=True,timeout=800,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
  check(not p.returncode,'未能识别对白，请检查声音，或关闭重复检测仅分析停顿')
  lines=json.loads(job.with_suffix('.jsonl').read_text(encoding='utf8'))
  texts=[t for a,z,t in lines]
  replies=astra.chunks('仅在后面紧接着明显重说同一句、同义重录或口误重来时建议删除本句。保留最后完整句、不同数字和有意强调。reason 给出理由。', [dict(line=t,next=texts[i+1:i+4]) for i,t in enumerate(texts)],dict(remove='boolean',reason='string'),28)
  for (u,v,t),reply in zip(lines,replies):
   if reply['remove']:spans.append([max(0,round(u*fps())),min(b,round(v*fps())),'疑似重录 · '+t+' · '+reply['reason'][:36]])
 return dict(spans=sorted(spans),wav=wav,video=l,total=b,audio=r)
def retain(spans,keep,total):
 boundaries=[];head=0
 for j,(a,b,label) in enumerate(spans):
  if j not in keep:continue
  if a-head>=2:boundaries.append((head,a))
  head=max(head,b)
 if total-head>=2:boundaries.append((head,total))
 check(boundaries and sum(b-a for a,b in boundaries)>=fps()*.5,'保留内容太短，请减少勾选范围')
 return boundaries
def apply_speech(w,h,data,plan,chosen):
 check(chosen and all(type(j)==int and 0<=j<len(plan['spans']) for j in chosen),'请勾选要删除的区间')
 l=plan['video'];wav=plan['wav'];pos=0;video=[];audio=[]
 segments=retain(plan['spans'],set(chosen),plan['total'])
 check(len(segments)<=120,'保留片段超过 120 个，请分段处理')
 with wave.open(str(wav)) as src:
  for i,(a,b) in enumerate(segments):
   n=b-a;f=wav.parent/f'keep_{i}.wav';count=samples(pos,pos+n)
   src.setpos(min(samples(0,a),src.getnframes()))
   raw=src.readframes(count)
   with wave.open(str(f),'wb') as dst:
    dst.setparams((1,2,48000,0,'NONE','NONE'));dst.writeframes(raw.ljust(count*2,b'\0'))
   video.append(('V1',pos,pos+n,Path(l[6]),round(direct.source_in(w,l)*fps())+a,'video'))
   audio.append(('A1',pos,pos+n,f));pos+=n
 msg=direct.put(w,h,video,data,replace_lane='V1')
 try:
  now,tracks=direct.current(w)
  check([direct.frames(t) for t in tracks if t[0]=='V1']==[(j[1],j[2]) for j in video] and all(Path(t[6])==Path(l[6]) for t in tracks if t[0]=='V1') and [r for r in tracks if r[0]!='V1']==[r for r in data if r[0]!='V1'],'目标轨道已变更')
  direct.put(w,now,audio,tracks,replace_lane='A1')
 except Exception as e:raise ValueError('V1 已写入，A1 未通过。请检查并撤销本次编辑。'+str(e)) from e
 return msg+' · A1 已同步 · 保留 %.2f 秒'%(pos/fps())


def create_image(w,s,x):
 from PIL import Image,ImageOps
 check(x.get('confirm') is True and x.get('account')=='chatgpt' and not any(k in x for k in ('once','key','model','quality')),'请重连扩展并确认使用本机 Agent 账号生成。')
 idx=int(x['index']);check(0<=idx<len(s['shots']),'请重新选择镜头')
 c=s['shots'][idx]
 prompt=x['prompt'].strip()
 check(0<len(prompt)<=2400,'请检查提示词，限 2400 字')
 W,H=dims();check(0<W*H<=4096*4096,'图片适配支持至 4K')
 src=astra.generate_image(prompt,W,H)
 contexts.verify(w);w.active(x['version'])
 check(studio.read(w)['rev']==s['rev'],'生成期间分镜已变动，图片仅保存在本机 Agent 中。')
 f=studio.folder(w)/(studio.uid()+'.png')
 with Image.open(src,formats=['PNG','JPEG','WEBP']) as img:
  check(img.width*img.height<=4096*4096*2,'返回图片分辨率异常')
  img.load()
  ImageOps.fit(img.convert('RGBA' if 'A' in img.getbands() else 'RGB'),(W,H),method=Image.Resampling.LANCZOS).save(f)
 studio.generated(w,f)
 import agent_host
 name='Agent 生图' if agent_host.external() else 'GPT Image'
 k=studio.add(w,s,f);s['library'][k].update(label=name+' · '+c['id'],created=True,model=name if agent_host.external() else 'GPT Image · ChatGPT')
 c['options'].insert(0,k)
 studio.save(w,s)
 return studio.view(w,s,'Agent 已生成一张候选，请核对后采用。未改变时间轴。')
def execute(w,x):
 op=x.get('op');w.active(x['version']);contexts.verify(w)
 if str(op).startswith('director'):
  import director_flow
  return director_flow.dispatch(w,x)
 s=studio.read(w)
 if op not in ('music','applyMusic'):check(s['rev']==x.get('rev'),'分镜已变动，请刷新')
 if op in ('polishText','extractOriginal'):
  import story_tools
  i=int(x['index']);check(0<=i<len(s['shots']),'镜头已更改')
  if op=='polishText':return story_tools.polish(s['shots'][i])
  return story_tools.extract(w,s,i,x['snapshot'])
 if op in ('clip','adopt'):
  import shot_media
  try:return (shot_media.create if op=='clip' else shot_media.adopt)(w,s,x)
  finally:studio.progress=''
 if op=='image':return create_image(w,s,x)
 if op=='prompt':
  i=int(x['index']);check(0<=i<len(s['shots']),'镜头已变化')
  a=astra.single('把分镜转为一张商业宣传片静帧的中文画面提示词，构图主体放在裁切安全区，明确光线、机位、色彩与画面层次，遵循需求，不添加未提供的数据与商标。',dict(shot=astra.brief(s['shots'][i]),style=x['style'][:1800],canvas=dims()),prompt='string')
  return dict(prompt=a['prompt'][:2400])
 import edit_recipe as recipe
 h,data=direct.current(w,allow_empty=op in ('rough','applyRough','conform','applyConform'))
 if op=='learnCut':
  item=recipe.learn(w,h,data,x['name'],x.get('note',''))
  return dict(message=f"已保存 {item['count']} 段剪辑经验 · 中位镜长 {item['median']} 秒")
 sig=timeline.signature(h,data)
 now=time.monotonic()
 for key in list(plans):
  if now-plans[key]['time']>1200:plans.pop(key)
 if op in ('applyConform','applyRough','applyTransition','applySpeech','applyMusic'):
  token=x.get('token','');p=plans.get(token)
  check(p and x.get('confirm') is True and p['action']==op and p['scope']==w.target and p['version']==x['version'] and p['sig']==sig,'计划已失效，工程、剪点或版本发生变化，请重新分析')
  if op!='applyMusic':check(all(Path(f).is_file() and stamp(f)==st for f,st in p['files'].items()),'素材已变化，请重新生成方案')
  plans.pop(token)
  if op=='applyConform':
   check(s['rev']==p['state']['rev'],'分镜已变化，请重做预览')
   return dict(message=recipe.apply(w,h,data,p['state'],p['tracks']))
  if op=='applyRough':
   check(s['rev']==p['state']['rev'],'匹配已更新，请重新分析')
   check(h[11]=='free','请先解锁 V1')
   msg=direct.put(w,h,p['jobs'],data,replace_lane='V1')
   s=p['state'];s.update(sequence=h[5],sequenceProject=h[1]);studio.save(w,s)
  elif op=='applySpeech':
   msg=apply_speech(w,h,data,p['speech'],x['chosen'])
  elif op=='applyTransition':msg=direct.put(w,h,[p['job']],data)
  else:
   d,bank=sound.get(w);check(bank['rev']==p['rev'],'音频素材有更新，请重新规划')
   msg=direct.audio_batch(w,h,p['music'],data,p['files'],p.get('failedAudio'));sound.save(d,p['bank'])
  return dict(message=msg)
 p=dict(scope=w.target,version=x['version'],sig=sig,time=now,action='apply'+op.capitalize())
 out=dict(sequence=w.label,lines=[]);files=[]
 if op=='conform':
  from collections import Counter
  try:tracks,notes=recipe.prepare(w,s,x,sig)
  finally:studio.progress=''
  recipe.plan_check(h,data,tracks)
  p.update(state=s,tracks=tracks)
  files=[j[3] for lane in tracks.values() for j in lane]
  counts=Counter(r[0] for r in data)
  lanes=' · '.join(t+' '+str(len(rows))+' 段' for t,rows in tracks.items())
  out['lines']=[studio.timeline_code(s['targetFrames'])+' · '+lanes,'将整轨覆盖 '+ '、'.join(t+'（原 '+str(counts[t])+' 段）' for t in tracks if t in ('V1','A1'))+'。上层花字仅补空位。其余轨道不移动。']+notes
  out['clips']=[dict(text=f'A1 · {a}–{b} 帧',url=w.register(path)['url'],energy=0) for _,a,b,path in tracks.get('A1',[])]
 elif op=='rough':
  check(x.get('pose') or x.get('beat'),'请选择动作匹配或提供节奏参考音乐')
  check(h[11]=='free','请先解锁 V1')
  check(float(x.get('seconds',0))>0,'请输入有效全片时长')
  jobs,report=studio.cut(w,s,float(x.get('seconds') or 0),sig,options=x)
  recipe.check_ranges(jobs)
  p.update(jobs=jobs,state=s)
  files=[j[3] for j in jobs]
  out['lines']=report+[f"{c['id']} · {a}–{b} 帧 · {Path(f).name} · 入点 {off/fps():.2f} 秒" for c,(_,a,b,f,off,k) in zip(s['shots'],jobs)]
 elif op=='transition':
  job,desc=transition(w,h,data,x);check(job,desc)
  p['job']=job;files=[job[3]]+[r[6] for r in data if r[0]=='V1' and direct.frames(r)[0]<job[2] and direct.frames(r)[1]>job[1]]
  out.update(lines=[desc],preview=w.register(job[3])['url'])
 elif op=='speech':
  speechplan=speech(w,h,data,x);p['speech']=speechplan
  check(speechplan['spans'],'未检测到需要删减的内容，原序列已保留')
  out.update(audio=w.register(speechplan['wav'])['url'],spans=speechplan['spans'])
  files=[speechplan['wav'],speechplan['video'][6],speechplan['audio'][6]]
 elif op=='music':
  d,bank=sound.get(w);check(bank['rev']==x.get('bankRev'),'音频已变化，请重新载入')

  cues=score_music(w,s,bank)
  p['rev']=bank['rev']
  bank['cues']=[c for c in bank['cues'] if c['kind']!='music']+cues
  bank['rev']+=1
  mix=sound.render(w,d,dict(bank,cues=cues),xml=False)
  jobs=[('A3',a,b,path) for _,a,b,path in mix['audio'][2]]
  failed=mix.get('failedAudio',[])
  check(len(jobs)+len(failed)==len(cues),'曲段重叠，请检查')
  if failed:
   p['failedAudio']=failed
   out['lines'].extend(r['name']+' 转码失败，保留其余曲段' for r in failed)
   cues=[c for c in cues if not any(r['a']==round(c['a']*fps()) and r['b']==round(c['b']*fps()) for r in failed)]
  p.update(bank=bank,music=jobs);files=[j[3] for j in jobs]
  out['clips']=[dict(text=f"{c['a']:.2f}–{c['b']:.2f} 秒 · {c['title']} · {bank['items'][c['item']]['name']} · 源入 {c['offset']:.2f} 秒",energy=c['energy'],url=w.register(j[3])['url']) for c,j in zip(cues,jobs)]
 else:raise ValueError('未知创作操作')
 token=secrets.token_hex(20);p['files']={str(f):stamp(f) for f in files}
 p['time']=time.monotonic()
 while len(plans)>=20:plans.pop(next(iter(plans)))
 plans[token]=p
 return dict(out,token=token,action=p['action'])
