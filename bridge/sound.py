from clockrate import fps,samples,dims,rate
import json,uuid,subprocess as sp,csv,urllib.parse,shutil,re,wave
import numpy as np
from pathlib import Path
from workflow import check,rows,EXT
import xmlbuild
EXT.update({'.flac':'audio/flac','.ogg':'audio/ogg','.aac':'audio/aac'})
def executable(w):
 exe=next((getattr(w,'tools',w.project.parent/'.director-tools')/'imageio_ffmpeg/binaries').glob('ffmpeg*.exe'),None) or shutil.which('ffmpeg')
 check(exe,'需要 FFmpeg')
 return exe
def ff(w,*a):
 return sp.run([executable(w),'-nostdin','-loglevel','error',*map(str,a)],capture_output=True,timeout=180,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
def save(d,s):
 tmp=d/'bank.tmp';tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(d/'bank.json')
def analyze(w,f,name,kind):
 check(f.suffix.lower() in EXT and EXT[f.suffix.lower()].startswith('audio/'),'只接收音频')
 res=ff(w,'-i',f,'-t',900,'-vn','-ar',8000,'-ac',1,'-f','f32le','-')
 y=np.frombuffer(res.stdout,'<f4')
 check(res.returncode==0 and len(y)>400 and np.max(abs(y))>.0001,'无法读取或静音文件 '+name)
 length=len(y)/8000
 env=np.sqrt((y[:len(y)//400*400].reshape(-1,400)**2).mean(1))
 if kind=='auto':kind='fx' if re.search('sfx|音效|whoosh|冲击|落地|转场|光标',name,re.I) or length<16 else 'music'
 return dict(path=str(f),name=name,kind=kind,seconds=round(length,3),peak=round(float(abs(y).max()),4),rms=round(float(y.std()),5),shape=[round(float(x.max()/env.max()),2) for x in np.array_split(env,min(88,len(env)))])
def sync_cues(w,d,s):
 if not getattr(w,'target',None):return d,s
 clips=w.meta['video'][0]
 cuts=[[a,b] for _,a,b,_ in clips]
 native=(w.d/'director-native.json').exists()
 plan={}
 if native:
  import studio
  plan=studio.read(w)
 if s.get('cuts')==cuts and s.get('directorDraft')==plan.get('directorDraft'):return d,s
 if not clips:return d,s
 end=cuts[-1][1]/fps()
 old=s.get('cues',[])
 if old and ('cuts' in s or w.meta.get('retimed') or max(c['b'] for c in old)>end+.02):
  by_time={(c['kind'],round(c['a']*fps()),round(c['b']*fps())):c for c in old}
  cues=[]
  for k,a,b,title in [('music',0,cuts[-1][1],'全片配乐')]+[('fx',a,min(a+20,b),name) for name,a,b,f in clips[1:]]:
   cues.append(by_time.get((k,a,b),dict(kind=k,a=a/fps(),b=b/fps(),title=title,item=None)))
  (d/('before-'+uuid.uuid4().hex+'.json')).write_text(json.dumps(s,ensure_ascii=False),encoding='utf8')
  s.update(cues=cues,rev=s['rev']+1)
 if native:
  mapping={c.get('start'):c for c in plan['shots']}
  for cue in s['cues']:
   if cue.get('kind')!='fx' or cue.get('pinned'):continue
   shot=mapping.get(round(cue['a']*fps()))
   if shot:cue['title']=shot['id']+' · '+(shot.get('sfx') or shot.get('desc') or cue['title'])[:90]
  if 0 in mapping and mapping[0].get('sfx') and not any(c['kind']=='fx' and not c['a'] for c in s['cues']):
   s['cues'].append(dict(a=0,b=min(.8,cuts[0][1]/fps()),title='S01 · '+mapping[0]['sfx'],kind='fx',item=None))
  s['directorDraft']=plan.get('directorDraft')
  s['directorHint']=plan.get('directorBrief','')
  s['rev']+=1
 s['cuts']=cuts;save(d,s)
 return d,s
def get(w):
 ledger=w.ledger();v=ledger['version'] if ledger['stage']==7 else ledger['approved'].get('7','panel-audio')
 d=w.d/'sound'/v;d.mkdir(exist_ok=True,parents=True)
 if (d/'bank.json').exists():
  s=json.loads((d/'bank.json').read_text(encoding='utf8'))
  for u in s['items']:
   if u.get('local') and not u.get('score') and '光标' in u['name']:u['kind']='fx'
  return sync_cues(w,d,s)
 s=dict(items=[],cues=[],rev=0)
 if v!='panel-audio' and (d.parent/'panel-audio/bank.json').exists():
  s=json.loads((d.parent/'panel-audio/bank.json').read_text(encoding='utf8'));save(d,s);return sync_cues(w,d,s)
 for r in rows(w.d/'声音落点.csv'):
  f=Path(r['文件']);kind='music' if r['轨道'] in ['A3','A5'] else 'fx'
  if not f.exists():continue
  idx=next((i for i,u in enumerate(s['items']) if u['path']==str(f)),None)
  if idx is None:
   idx=len(s['items']);s['items'].append(analyze(w,f,f.name,kind))
  s['cues'].append(dict(a=float(r['入秒']),b=float(r['出秒']),title=r['用途'],kind=kind,item=idx,offset=float(r['源入']),gain=float(r['基础增益dB']),fade=[float(r['淡入']),float(r['淡出'])]))
 if not s['cues']:
  end=w.meta['frames']/fps()
  check(end>0,'请先在当前序列完成 V1 粗剪，再选配声音')
  s['cues']=[dict(a=0,b=end,title='全片配乐',kind='music',item=None)]
  for name,a,b,f in w.meta['video'][0][1:]:s['cues'].append(dict(a=a/fps(),b=min(a/fps()+.8,b/fps()),title=name,kind='fx',item=None))
 save(d,s);return sync_cues(w,d,s)
def free_audio(h,data,a,b):
 import direct
 locked=next((k[6:].split(',') for k in h if k.startswith('ALOCK:')),[])
 top=max([1]+[int(r[0][1:]) for r in data if re.fullmatch('A[0-9]+',r[0]) and direct.frames(r)[0]<b and direct.frames(r)[1]>a])
 return next(('A'+str(i) for i in range(top+1,min(9,int(h[6]))+1) if str(i) not in locked),None)

def prepare_audio(w,item):
 import studio
 source=Path(item['source'])
 check(studio.media_key(source)==item['sourceKey'],'原音频已变化，请重新检索')
 dest=w.d/'sound'/('place-'+uuid.uuid4().hex+'.wav')
 a,b=item['a'],item['b']
 if 'offset' in item:
  import sound_design
  sound_design.render(w,item,source,dest)
 else:
  gain='-16' if item['kind']=='music' else '-9'
  studio.encode(w,'-i',source,'-af',f'aresample=48000,volume={gain}dB,apad,atrim=end_sample={samples(a,b)},afade=t=out:st={max(0,(b-a)/fps()-.1)}:d=0.1','-ar',48000,'-ac',2,'-c:a','pcm_s16le',dest)
 studio.generated(w,dest)
 item.update(file=str(dest),stamp=studio.media_key(dest))

def report(w,text,current=0,total=0):
 import time
 w.audioProgress=dict(text=text,current=current,total=total,updated=time.monotonic())

def scan_status(w):
 import time
 status=getattr(w,'audioProgress',None)
 if not status:return dict(text='')
 return dict(status,waiting=int(time.monotonic()-status['updated']))

def library(w,x):
 if x['op']!='audioScan':return _library(w,x)
 report(w,'读取 Premiere 序列和声音落点')
 try:return _library(w,x)
 finally:w.audioProgress=None

def _library(w,x):
 import direct,studio,addon,budget,timeline,sound_design as design
 h,data=direct.current(w);d,s=get(w)
 check(s['rev']==x['rev'],'音频已更新，请刷新')
 manual=x['op']=='audioAt';issues=[];todo=[]
 def job(u,a,b):
  return dict(lane='待分配',name=u['name'],a=a,b=b,source=u['path'],sourceKey=u['sourceKey'],kind=u['kind'])
 if manual:
  u=s['items'][x['item']];a=round(float(h[3])*fps())
  check(a>=0,'播放头位置无效')
  u.setdefault('sourceKey',studio.media_key(Path(u['path'])))
  todo=[job(u,a,a+max(1,round(u['seconds']*fps())))]
 else:
  budget.check_open()
  ids=[];known={u.get('sourceKey'):i for i,u in enumerate(s['items'])}
  report(w,'扫描音频库及子目录')
  files=[]
  if x.get('fromBank'):
   files=[Path(u['path']) for u in s['items'] if u.get('local')]
   check(files,'请先上传音频或检索本地音频库')
  for f in (() if x.get('fromBank') else studio.scan(x['folder'],w,{'.mp3','.wav','.m4a','.flac','.ogg','.aac'})):
   files.append(f)
   report(w,f'扫描文件夹 · 已发现 {len(files)} 个音频文件')
  for i,u in enumerate(s['items']):
   if u.get('local') and not u.get('sourceKey'):
    try:u['sourceKey']=studio.media_key(Path(u['path']));known[u['sourceKey']]=i
    except OSError:pass
  plan=studio.read(w)
  script=' '.join(re.sub(r'[^a-z0-9一-龥]','',str(c.get(k) or '').lower()) for c in plan['shots'] for k in ('line','voice','original'))
  for pos,f in enumerate(files,1):
   report(w,'分析音频 · '+f.name,pos,len(files))
   try:
    key=studio.media_key(f)
    if key not in known:
     u=analyze(w,f,f.name,'auto');u.update(local=True,sourceKey=key)
     known[key]=len(s['items']);s['items'].append(u)
    ids.append(known[key])
    design.profile(w,s['items'][known[key]],data,script)
   except Exception as exc:issues.append(f.name+' '+str(exc)[:80])
  if not x.get('fromBank'):s.update(libraryFolder=x['folder'],libraryIds=ids)
  s['designIds']=ids
  save(d,s)
  todo=design.schedule(w,s,plan,data,ids,issues,report)
  excluded=sum(bool(s['items'][i].get('excluded')) for i in ids)
  if excluded:issues.append(f'{excluded} 条疑似配音仅保留候选')
  if any(t['kind']=='music' for t in todo):
   report(w,'分析 A1 原声强弱 · 计算配乐避让')
   try:env=design.dialogue(w,data)
   except Exception as e:issues.append('未读取原声，保留基础响度 '+str(e)[:70]);env=[]
   for t in todo:
    if t['kind']!='music':continue
    start=round(t['a']*20/fps());stop=round(t['b']*20/fps())+2
    t['duck']=[round(float(v),3) for v in env[start:stop]]+[0]
 if manual:
  now,live=direct.current(w)
  check(timeline.signature(now,live)==timeline.signature(h,data) and round(float(now[3])*fps())==a,'播放头已移动，请重新采用')
  item=todo[0];lane=free_audio(h,data,a,item['b']);check(lane,'请添加或解锁上层音轨')
  prepare_audio(w,item);now,_=direct.current(w)
  check(round(float(now[3])*fps())==a,'播放头已移动，请重新采用')
  message=direct.put(w,h,[(lane,a,item['b'],item['file'])],data)+' · '+lane
  item['lane']=lane
 else:
  report(w,f'Codex 匹配完成 · 准备铺排 {len(todo)} 段')
  n,message=(addon.run_batch(w,h,data,'音频库',todo,notify=lambda i,name:report(w,'写入并回读 · '+name,i,len(todo))) if todo else (0,''))
  report(w,f'整理候选 · 已写入 {n} 段')
  message=f'检索到 {len(ids)} 条 · '+(message if todo else '匹配未完成' if any(v.startswith('匹配未完成') for v in issues) else '没有新的合适落点，可手动采用')
 for t in todo:
  if not t.get('failure'):
   u=next(v for v in s['items'] if v['path']==t['source'])
   design.remember(u,t)
   if not manual:u['kind']=t['kind']
 s['rev']+=1;save(d,s)
 return dict(message=message+(' · '+'，'.join(issues[:3]) if issues else ''))

def live_placements(s,data):
 import direct
 clips={str(Path(r[6])).casefold():r for r in data if r[0].startswith('A') and r[5]=='online' and r[6]}
 for i,u in enumerate(s['items']):
  import sound_design
  for p in sound_design.records(u):
   r=clips.get(str(Path(p['file'])).casefold())
   if not r:continue
   a,b=direct.frames(r)
   hit=dict(index=i,lane=r[0],start=a,end=b,kind=p['kind'],reason=p.get('reason','手动采用'),offset=p.get('offset',0),gain=p.get('gain',0))
   u['live']=hit;u.setdefault('uses',[]).append(hit)
   for c in s['cues']:
    if c['kind']==p['kind'] and round(c['a']*fps())<=a<round(c['b']*fps()):
     c.setdefault('onSequence',[]).append(hit);break

def view(w):
 d,s=get(w)
 live_placements(s,getattr(w,'clips',[]))
 for u in s['items']:u['url']=(w.register(u['path']) or {}).get('url','')
 s.pop('cloud',None)
 return s
def upload(w,h,n):
 w.active(urllib.parse.unquote(h.headers['X-Sound-Version']))
 d,s=get(w);name=Path(urllib.parse.unquote(h.headers['X-Name'])).name;ext=Path(name).suffix.lower()
 check(EXT.get(ext,'').startswith('audio/') and 0<n<=536870912,'单文件上限 512 MB，仅音频')
 f=d/(uuid.uuid4().hex+ext)
 with f.open('xb') as out:
  while n:
   buf=h.rfile.read(min(n,1048576));check(buf,'上传中断');out.write(buf);n-=len(buf)
 kind=h.headers['X-Kind'];check(kind in ['auto','music','fx'],'类型错误')
 u=analyze(w,f,name,kind);u['local']=True;s['items'].append(u);s['rev']+=1;save(d,s)
 return dict(index=len(s['items'])-1)
def synth(f,kind,duration,preset):
 rate=24000;t=np.arange(round(rate*duration))/rate;rng=np.random.default_rng(73)
 if kind=='fx':
  if preset=='hit':y=np.sin(6.283*(58*t+12*(1-np.exp(-25*t))))*np.exp(-9*t)+.15*rng.normal(size=t.size)*np.exp(-50*t)
  elif preset=='ding':y=sum(np.sin(6.283*t*k) for k in [880,1320,1760])*np.exp(-6*t)
  else:
   u=t/duration;noise=rng.normal(size=t.size)
   y=np.convolve(noise,np.hanning(22),'same')*np.exp(-30*(u-.44)**2)
 else:
  beat=60/({'calm':84,'lift':120,'pulse':108}[preset]);step=(t/beat).astype(int);u=t%beat
  roots=np.array([48,43,45,41])[(step//4)%4];notes=roots+np.array([12,19,24,19,16,24,19,26])[(t*2/beat).astype(int)%8]
  notes=np.where((roots==45)&(notes==61),60,notes)
  hz=lambda x:440*2**((x-69)/12)
  env=t%(beat/2);y=np.sin(6.283*hz(notes)*env)*np.exp(-9*env)*np.minimum(1,env*150)
  y+=.42*np.sin(6.283*hz(roots-12)*u)*np.sin(np.pi*u/beat)
  if preset!='calm':y+=.5*np.sin(6.283*(53*u+4*(1-np.exp(-29*u))))*np.exp(-16*u)+.05*rng.normal(size=t.size)*np.exp(-45*env)
 y*=np.minimum(1,t*140)*np.minimum(1,(duration-t)*10)
 with wave.open(str(f),'wb') as out:
  out.setparams((1,2,rate,0,'NONE','NONE'));out.writeframes((y/max(abs(y).max(),1e-6)*24000).astype('<i2').tobytes())
def score_wav(f,kind,sec,plan):
 rate=48000;music=kind=='music';rng=np.random.default_rng(27)
 unit=60/float(np.clip(plan['bpm'],40,200)) if music else 1.
 cycle=round(unit*float(np.clip(plan['beats'],1,32))*rate) if music else round(sec*rate)
 n=round(sec*rate);buf=np.zeros(min(n,cycle),dtype=np.float32)
 check(1<=len(plan['events'])<=96,'Codex 返回的声音事件数量异常，请重试')
 for event in plan['events']:
  check(len(event)==6 and np.isfinite(event).all(),'声音事件格式错误，请重试')
  at,dur,typ,a,b,gain=event
  start=round(at*unit*rate);typ=round(typ)
  if start<0 or start>=len(buf) or dur<=0 or not 0<=typ<=5:continue
  size=min(round(dur*unit*rate),len(buf)-start)
  if size<48:continue
  t=np.arange(size)/rate;u=t/(size/rate)
  freq=440*2**((np.clip(a+(b-a)*u,20,108)-69)/12)
  if typ==3:freq=48+100*np.exp(-34*t)
  phase=np.cumsum(freq)*(2*np.pi/rate)
  y=np.sin(phase)
  if typ==0:y=(y+.18*np.sin(2*phase))*np.minimum(1,t*35)
  if typ==1:y=(y+.4*np.sin(2*phase)+.15*np.sin(3*phase))*np.exp(-5*t)
  if typ==2:y=(y+.35*np.sin(2.71*phase))*np.exp(-3*t)
  if typ==3:y*=np.exp(-12*t)
  if typ>=4:
   noise=rng.normal(size=size)
   y=(noise-np.roll(noise,1))*np.exp(-38*t) if typ==5 else (.36*noise+.24*y)*np.sin(np.pi*u)
  buf[start:start+size]+=np.clip(gain,0,1)*y*np.minimum(1,t*600)*np.minimum(1,(1-u)*18)
 peak=float(np.max(abs(buf)));check(peak>.0001,'乐谱没有有效声音，请调整需求')
 out=np.tile(buf,(n+len(buf)-1)//len(buf))[:n];fade=min(n//4,rate if music else 960)
 out[-fade:]*=np.linspace(1,0,fade)
 with wave.open(str(f),'wb') as wav:
  wav.setparams((1,2,rate,0,'NONE','NONE'));wav.writeframes((out*(26000/peak)).astype('<i2').tobytes())

def choose(c,u,i):
 length=c['b']-c['a'];check(c['kind']==u['kind'],'类型不符')
 check(u['seconds']>=length-.05 or c['kind']=='fx','音乐时长不足，请选择更长的音乐')
 level=.024/max(u['rms'],.0001) if c['kind']=='music' else .105/max(u['peak'],.0001)
 c.update(item=i,offset=0,gain=round(20*np.log10(min(2,level)),2),fade=[.25,min(1.5,length/3)] if c['kind']=='music' else [.005,.045])
def apply(w,x,commit=True):
 w.active(x['version']);d,s=get(w);op=x['op'];check(x['rev']==s['rev'],'音频已更新，请刷新')
 if op=='addFx':
  import direct
  h,tracks=direct.current(w)
  frame=round(float(h[3])*fps())
  end=max(direct.frames(r)[1] for r in tracks if r[0]=='V1')
  check(0<=frame<end,'请将播放头放在粗剪范围内')
  for cue in s['cues']:
   if cue['kind']!='fx':continue
   a,b=round(cue['a']*fps()),round(cue['b']*fps())
   if a==frame:return dict(frame=frame)
   check(not a<frame<b,'此处已有音效落点，请选择现有落点或移动播放头')
   if a>frame:end=min(end,a)
  s['cues'].append(dict(kind='fx',a=frame/fps(),b=min(frame+round(fps()),end)/fps(),title='手动音效',item=None))
  s['cues'].sort(key=lambda c:c['a'])
  s['rev']+=1;save(d,s)
  return dict(frame=frame)
 c=s['cues'][int(x['cue'])]
 import astra
 if op=='generate':
  k=x['kind'];check(k in ('music','fx'),'类别错误')
  sec=float(x['duration']);check(.5<=sec<=(180 if k=='music' else 30),'时长超出范围')
  check(x.get('provider','local')=='local','仅使用 ChatGPT 设计和本机合成，请重连扩展。')
  f=d/(uuid.uuid4().hex+'.wav')
  plan=astra.music(x,c)
  score_wav(f,k,sec,plan);name='Codex · '+plan['title'][:40]
  check(get(w)[1]['rev']==x['rev'],'生成期间音频列表发生变化，请刷新后重试')
  s['items'].append(dict(analyze(w,f,name,k),score=plan,local=True))
 elif op=='auto':
  count=0;pool=[];rows=[]
  for target in s['cues']:
   if target.get('pinned'):continue
   typ=target['kind'];length=target['b']-target['a']
   pattern=('轻快|开场|对话|light' if target['a']==0 else '大气|史诗|epic|激昂') if typ=='music' else ('hit|落地|重击|impact' if '强调' in target['title'] else '光标|科幻|sci' if '外星' in target['title'] else '转场|穿梭|zoom|whoosh')
   options=[(3*bool(re.search(pattern,u['name'],re.I))-abs(np.log(u['seconds']/length)),j) for j,u in enumerate(s['items']) if u.get('local') and not re.search('对白|配音|旁白|角色配音|解说|人声|voiceover|narration',u['name'],re.I) and u['kind']==typ and (u['seconds']>=length-.05 or typ=='fx' and length*.25<=u['seconds']<=length*5)]
   if typ=='fx':options=[pair for pair in options if pair[0]>0 or re.search(pattern,s['items'][pair[1]]['name'],re.I) or not re.search('落地|冲击|hit|impact|whoosh|穿梭|zoom|科幻|外星|sci|转场',s['items'][pair[1]]['name'],re.I)]
   if options:
    ids=[j for _,j in sorted(options,reverse=True)[:8]];pool.append((target,ids))
    rows.append(dict(cue=target['title'],start=target['a'],duration=length,options=[dict(name=Path(s['items'][j]['name']).name,seconds=s['items'][j]['seconds']) for j in ids]))
  for (target,ids),a in zip(pool,astra.chunks('为每个声音落点选出最契合节奏与语义的音乐或音效，choice 为本行 options 从0开始的序号。',rows,dict(choice='integer'))):
   if not 0<=a['choice']<len(ids):continue
   j=ids[a['choice']];choose(target,s['items'][j],j);count+=1
  check(count,'没有匹配的上传音频，已保留原搭配')
  s['matched']=count
 elif op=='use':
  j=int(x['item']);choose(c,s['items'][j],j);c['pinned']=True
 elif op=='render':return render(w,d,s)
 else:raise ValueError('操作无效')
 s['rev']+=1
 if not commit:return dict(plan=s)
 save(d,s);return dict(index=len(s['items'])-1,matched=s.get('matched',0))
def retry_conversion(w,item):
 import studio
 spec=item['conversion'];source=Path(spec['source']);f=Path(item['file']).with_name('retry_'+uuid.uuid4().hex+'.wav');item['file']=str(f)
 check(source.is_file() and (not spec.get('key') or studio.media_key(source)==spec['key']),'原音频已变化')
 check(f.parent.parent==w.d/'sound' and not f.exists(),'转码目标已被占用')
 result=ff(w,'-ss',spec['offset'],'-i',source,'-af',spec['af'],'-ar',48000,'-ac',2,f)
 check(result.returncode==0,'音频转码失败')
 item.update(stamp=studio.media_key(f));item.pop('conversion')

def render(w,d,s,xml=True):
 key=uuid.uuid4().hex;folder=w.d/'sound'/key;folder.mkdir()
 meta=json.loads(json.dumps(w.meta));meta['name']='Mix_'+key[:8];tracks=[[],[]];meta['audio']=meta['audio'][:1]+tracks
 for j,c in enumerate(s['cues']):
  if c['item'] is None:continue
  u=s['items'][c['item']];a,b=round(c['a']*fps()),round(c['b']*fps());dur=(b-a)/fps()
  f=folder/f"{j:02}_{c['kind']}.wav";fi,fo=c['fade']
  af=f"aresample=48000,volume={c['gain']}dB,apad,atrim=end_sample={samples(a,b)},afade=t=in:d={max(.001,fi)},afade=t=out:st={max(0,min(dur,u['seconds'])-fo)}:d={max(.001,fo)}"
  try:
   result=ff(w,'-ss',c['offset'],'-i',u['path'],'-af',af,'-ar',48000,'-ac',2,f)
   check(result.returncode==0,'转码失败 '+u['name'])
  except Exception:
   if xml:raise
   import studio
   try:key=studio.media_key(Path(u['path']))
   except OSError:key=''
   meta.setdefault('failedAudio',[]).append(dict(lane='A2' if c['kind']=='fx' else 'A3',a=a,b=b,name=u['name'],file=str(folder/('retry_'+str(j)+'.wav')),conversion=dict(source=str(u['path']),offset=c['offset'],af=af,key=key),failure='转码失败'))
   continue
  lane=tracks[0 if c['kind']=='fx' else 1]
  if lane and lane[-1][2]>a:
   lane=next((l for l in meta['audio'][3:] if l[-1][2]<=a),None)
   if lane is None:lane=[];meta['audio'].append(lane)
  lane.append([c['title'],a,b,str(f)])
 (folder/'tracks.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
 (folder/'配音方案.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8')
 if not xml:return meta
 xmlbuild.build(folder)
 return dict(key=key,path=str(folder/'timeline.xml'),count=sum(map(len,meta['audio'][1:])))
