"""Model-free signal measurements, Codex cue decisions and frame-accurate PCM mixing."""
import math,re,wave,tempfile
from pathlib import Path
import numpy as np
from clockrate import fps,samples
from workflow import check

def features(y):
 # 10 ms hop. Process bounded chunks so a long track never needs a full spectrogram.
 y=np.asarray(y,dtype=np.float32)
 win=np.hanning(256);freq=np.fft.rfftfreq(256,1/8000)
 frames=np.lib.stride_tricks.sliding_window_view(np.pad(y,(0,255)),256)[::80]
 rms=[];bands=[];attack=[];last=np.zeros(129)
 for j in range(0,len(frames),2000):
  f=frames[j:j+2000]
  z=abs(np.fft.rfft(f*win))
  rms.extend(np.sqrt(np.mean(f*f,axis=1)))
  bands.extend(np.stack([z[:,freq<240].sum(1),z[:,(freq>=240)&(freq<1800)].sum(1),z[:,freq>=1800].sum(1)],1))
  attack.extend(np.maximum(0,np.diff(z,axis=0,prepend=last[None,:])).sum(1))
  last=z[-1]
 rms=np.array(rms);bands=np.array(bands);attack=np.array(attack)
 attack=np.maximum(attack-np.median(attack),0)
 def salient(signal,space,limit):
  picked=[]
  for i in np.argsort(-signal):
   if signal[i]<max(.00001,signal.max()*.13):break
   if all(abs(i-k)>=space for k in picked):picked.append(int(i))
   if len(picked)>=limit:break
  return sorted(picked)
 hits=salient(attack,14,10)
 bpm=None;beat=[]
 if len(attack)>400 and len(hits)>=4:
  n=1<<(len(attack)*2-1).bit_length()
  corr=np.fft.irfft(abs(np.fft.rfft(attack,n))**2,n)
  lag=int(np.argmax(corr[30:101]))+30
  if corr[lag]>.15*corr[0]:
   bpm=round(6000/lag,1)
   phase=int(np.argmax(np.bincount(np.arange(len(attack))%lag,weights=attack)))
   beat=[round(i/100,2) for i in range(phase,len(attack),lag)]
 duration=len(y)/8000
 step=max(10,math.ceil(len(rms)/32))
 # Segment boundaries from changes in level and spectral colour.
 level=np.array([np.sqrt(np.mean(rms[i:i+step]**2)) for i in range(0,len(rms),step)])
 energy=np.round(100*level/max(1e-9,level.max())).astype(int)
 colour=np.array([bands[i:i+step].mean(0) for i in range(0,len(rms),step)])
 colour/=np.maximum(1e-8,colour.sum(1,keepdims=True))
 delta=np.abs(np.diff(energy))/100+np.abs(np.diff(colour,axis=0)).sum(1)
 changes=salient(delta,3,5) if len(delta) else []
 share=bands.sum(0);share=share/max(1e-8,share.sum())
 return dict(version=2,bpm=bpm,beats=beat,attacks=[k/100 for k in hits],impact=round(int(np.argmax(attack))/100,2),
             bands=np.round(share,2).tolist(),step=step/100,energy=energy.tolist(),
             changes=[(k+1)*step/100 for k in changes],high=round(int(np.argmax(level))*step/100,2),
             onset=round(int(np.argmax(rms>rms.max()*.07))/100,2))

def speech(u,data):
 p=Path(u['path'])
 return (any(r[0]=='A1' and Path(r[6])==p for r in data) or
         bool(re.search(r'旁白|配音|对白|口播|人声|台词|解说|角色配音|女声|男声|角色_\d|voice.?over|narration|dialogue|干声',p.stem,re.I))
         or len(re.findall('[\u4e00-\u9fff]',p.stem))>=6 and bool(re.search('[，。？！]',p.stem)))

def profile(w,u,data,script=''):
 import sound
 if u.get('features',{}).get('version')!=2:
  r=sound.ff(w,'-i',u['path'],'-vn','-t',900,'-ar',8000,'-ac',1,'-f','f32le','-')
  check(not r.returncode and len(r.stdout)>1600,'无法分析音频')
  u['features']=features(np.frombuffer(r.stdout,'<f4'))
 stem=re.sub(r'[^a-z0-9一-龥]','',Path(u['path']).stem.lower())
 same_text=len(stem)>=6 and stem[:6] in script and u['seconds']<45 and not re.search('音效|音乐|配乐',stem)
 u['excluded']='疑似配音，仅供手动采用' if speech(u,data) or same_text else ''

def describe(i,u):
 f=u['features']
 return dict(id=i,name=u['name'][:100],seconds=u['seconds'],hint=u['kind'],rms=u['rms'],
             **{k:f[k] for k in ('bpm','impact','attacks','bands','step','energy','changes','high','onset')},
             beats=f['beats'][:5])

def scene(plan,data):
 import direct
 bytime={c.get('start'):c for c in plan['shots']}
 video=[r for r in data if r[0]=='V1']
 rows=[]
 for i,r in enumerate(video):
  a,b=direct.frames(r)
  c=bytime.get(a) or (plan['shots'][i] if len(video)==len(plan['shots']) else {})
  rows.append([round(a/fps(),3),round(b/fps(),3),c.get('id',r[3][:24]),
               (c.get('line') or c.get('voice') or c.get('original',''))[:90],(c.get('desc') or r[3])[:70],
               ' '.join(str(c.get(k) or '')[:36] for k in ('sfx','move','transition','title')).strip()])
 return rows

def records(u):
 out=list(u.get('placements',[]))
 if u.get('lastFile') and not any(p['file']==u['lastFile'] for p in out):
  out.append(dict(file=u['lastFile'],kind=u['kind'],offset=0,reason='已有铺排'))
 return out

def remember(u,t):
 old=records(u)
 entry={k:t[k] for k in ('file','kind','offset','reason','gain','fade','lane','a','b') if k in t}
 if not any(r['file']==entry['file'] for r in old):old.append(entry)
 u.update(placements=old,lastFile=t['file'],lastLane=t['lane'],lastFrame=t['a'])

def schedule(w,s,plan,data,ids,issues,report):
 import astra,direct
 shots=scene(plan,data);end=max(direct.frames(r)[1] for r in data if r[0]=='V1')
 known={str(Path(p['file'])).lower():(i,p['kind']) for i,u in enumerate(s['items']) for p in records(u)}
 occupied=[];existing=[];todo=[]
 for r in data:
  if not re.fullmatch('A(?:[2-9]|[1-9][0-9]+)',r[0]):continue
  a,b=direct.frames(r);i,k=known.get(str(Path(r[6])).lower(),(-1,'unknown'))
  existing.append([i,k,round(a/fps(),3),round(b/fps(),3),r[0],r[3][:30]])
  occupied.append((i,k,a,b))
 pinned=[(c['kind'],round(c['a']*fps()),round(c['b']*fps())) for c in s['cues'] if c.get('pinned')]
 valid=[i for i in dict.fromkeys(ids) if not s['items'][i].get('excluded') and s['items'][i].get('features',{}).get('version')==2]
 if not valid:
  if ids:issues.append('未找到可自动使用的非对白素材')
  return []
 prompt="""你是该片声音导演。依据真实时间轴编排音乐和动作音效，不限于原落点。timeline 为起止秒、镜号、台词、画面、声音运镜转场花字。结合情绪起伏、叙事段落和对白留白，自主选曲、选源片段、做交叉淡变，保护原声片尾。可反复使用同一音乐的不同段及同一音效。排除人声、配音和不匹配文件。已有配乐区间不要叠第二层配乐，已有音效避免重复。assets.hint 仅初判。bands 低中高频比例，energy 每 step 秒相对强弱，changes 是段落变化候选，high 为最强区间，beats 为预测节拍开头，attacks 为源瞬态、impact 为最强冲击秒。不能仅凭文件名或响度臆造音色。返回 matches，可为空。asset 为素材编号，kind=music 或 fx。start 为音乐起点或音效希望击中的动作秒，offset 为源入秒，length 为选段秒，保留自然尾音。hit 是音效在原文件中的冲击秒（无需对齐填 -1），snap 控制音乐源入是否靠近节拍。gain 是响度归一后额外增益 dB，通常为0，fadeIn、fadeOut 秒；reason 简述镜头与声音选择理由。只在指定窗口内发起事件。"""
 fields={k:'number' for k in ('start','offset','length','hit','gain','fadeIn','fadeOut')}
 fields.update(asset='integer',kind='string',snap='boolean',reason='string')
 schema=dict(type='array',items=dict(type='object',properties={k:dict(type=v) for k,v in fields.items()},required=list(fields),additionalProperties=False))
 total=math.ceil(len(valid)/48)*math.ceil(len(shots)/100);count=0
 for j in range(0,len(shots),100):
  chunk=shots[j:j+100];left,right=chunk[0][0],chunk[-1][1]
  for start in range(0,len(valid),48):
   part=valid[start:start+48];count+=1
   report(w,f'等待 Codex 匹配 · {len(part)} 个音频，{len(chunk)} 个镜头 · 批次',count,total)
   request=dict(brief=plan.get('directorBrief','')[:650],timeline=chunk,window=[left,right],total=end/fps(),
                existing=[r for r in existing if r[2]<right and r[3]>left][:180],
                locked=[[k,a/fps(),b/fps()] for k,a,b in pinned if a/fps()<right and b/fps()>left][:120],
                assets=[describe(i,s['items'][i]) for i in part])
   try:matches=astra.single(prompt,request,matches=schema)['matches']
   except Exception as e:issues.append('匹配未完成 '+str(e)[:110]);continue
   for m in matches:
    try:
     i=m['asset'];kind=m['kind']
     check(i in part and kind in ('music','fx') and left<=m['start']<right,'匹配编号、时间或类型无效')
     u=s['items'][i];f=u['features'];off=max(0,m['offset']);hit=m['hit']
     if kind=='music' and m['snap'] and f['beats']:
      near=min(f['beats'],key=lambda v:abs(v-off))
      if abs(near-off)<.22:off=near
     dur=min(m['length'],u['seconds']-off)
     lead=hit-off if kind=='fx' and off<=hit<off+dur else 0
     a=round((m['start']-lead)*fps());b=min(end,round(right*fps()),a+round(dur*fps()))
     if a<0:off-=a/fps();a=0
     check(b>a,'音频源区间不足')
     if any(k==kind and l<b and r>a for k,l,r in pinned):continue
     if any(k==kind and ((kind=='music' and l<b and r>a) or (kind=='fx' and abs(l-a)<.12*fps())) for idx,k,l,r in occupied):continue
     if any(t['kind']==kind and ((kind=='fx' and abs(t['a']-a)<.12*fps()) or (kind=='music' and min(b,t['b'])-max(a,t['a'])>min(2*fps(),.4*min(b-a,t['b']-t['a'])))) for t in todo):continue
     fade=[max(0,min(v,(b-a)/fps()/2)) for v in (m['fadeIn'],m['fadeOut'])]
     todo.append(dict(lane='待分配',name=u['name'],a=a,b=b,source=u['path'],sourceKey=u['sourceKey'],kind=kind,offset=off,
                      gain=max(-12,min(6,m['gain'])),fade=fade,reason=m['reason'][:120]))
     existing.append([i,kind,a/fps(),b/fps(),'计划',m['reason'][:30]])
    except Exception as e:issues.append('单段跳过 '+str(e)[:80])
 return sorted(todo,key=lambda t:(t['kind']!='music',t['a']))

def dialogue(w,data):
 """Use 50 ms speech envelopes of A1 sources, including source-in and silence."""
 import sound,direct
 env=np.zeros(max([1]+[math.ceil(float(r[2])*20)+2 for r in data if r[0]=='A1']))
 cache={}
 for r in data:
  if r[0]!='A1' or r[5]!='online':continue
  start=round(float(r[1])*20);n=round(float(r[2])*20)-start
  if n<=0 or start<0:continue
  try:
   path=Path(r[6]);off=max(0,round(direct.source_in(w,r)*20))
   if path not in cache or len(cache[path])<off+n:
    check(path.is_file(),'A1 源不可读')
    duration=max(off+n,1200)/20
    if duration>1800:raise ValueError('长音源使用区间避让')
    raw=sound.ff(w,'-i',path,'-vn','-t',duration,'-ac',1,'-ar',8000,'-f','f32le','-')
    check(raw.returncode==0 and raw.stdout,'不可读取 A1')
    y=np.frombuffer(raw.stdout,'<f4')
    cache[path]=np.sqrt(np.mean(np.pad(y,(0,(-len(y))%400)).reshape(-1,400)**2,axis=1))
   seg=cache[path][off:off+n]
   check(len(seg)>0,'A1 为空')
   env[start:start+len(seg)]=np.maximum(env[start:start+len(seg)],np.clip((20*np.log10(seg+1e-8)+47)/17,0,1))
  except (ValueError,OSError,RuntimeError):env[start:start+n]=1
 held=np.maximum.reduce([np.pad(env,(6,2))[i:i+len(env)] for i in range(9)])
 return np.convolve(np.pad(held,(2,2)),np.ones(5)/5,mode='valid')

def render(w,t,source,dest):
 import studio
 n=samples(t['a'],t['b']);duration=n/48000
 music=t['kind']=='music';offset=t.get('offset',0)
 fi,fo=t.get('fade',[.15 if music else .003,.35 if music else .03])
 fi=min(fi,duration/2);fo=min(fo,duration/2)
 gain=t.get('gain',0)
 with tempfile.TemporaryDirectory() as tmp:
  pcm=Path(tmp)/'mix.f32'
  # Short FX have no meaningful integrated LUFS. Normalize their peak locally.
  norm='loudnorm=I=-22:TP=-3:LRA=11,' if music and duration>=3 else ''
  filters=norm+f'aresample=48000,apad,atrim=end_sample={n}'
  if fi:filters+=f',afade=t=in:d={fi:.6f}'
  if fo:filters+=f',afade=t=out:st={duration-fo:.6f}:d={fo:.6f}'
  studio.encode(w,'-ss',offset,'-t',duration,'-i',source,'-vn','-af',filters,'-ac',2,'-ar',48000,'-f','f32le',pcm)
  y=np.memmap(pcm,dtype='<f4',mode='r',shape=(n,2))
  try:
   peak=max(float(np.max(y)),float(-np.min(y)))
   check(math.isfinite(peak) and peak>1e-6,'选段无有效声音')
   if not norm:gain+=min(18,(-13 if music else -10)-20*math.log10(peak))
   scale=min(10**(gain/20),.89/peak)
   duck=t.get('duck',[0]);points=np.arange(len(duck))*2400
   with wave.open(str(dest),'wb') as f:
    f.setparams((2,2,48000,0,'NONE','NONE'))
    for j in range(0,n,48000):
     block=y[j:j+48000]*scale
     if music and len(duck)>1:
      depth=np.interp(np.arange(j,j+len(block)),points,duck)
      block*=np.power(10.,-7*depth[:,None]/20)
     f.writeframesraw(np.round(block*32767).astype('<i2').tobytes())
  finally:del y

