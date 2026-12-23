"""Local dialogue alignment. Only source offsets or an explicitly approved cutaway may change."""
import hashlib,json,math,re,sys,tempfile,time,threading
from contextvars import copy_context
from concurrent.futures import Future
import budget
QUICK_WAIT=10.0
from pathlib import Path
from difflib import SequenceMatcher
from functools import lru_cache
import numpy as np
import director_flow as df
from clockrate import fps
import studio,edit_recipe as er,sound

RATE=6000
def cached(root,parts,fn):
 key=hashlib.sha256(json.dumps(parts,sort_keys=True).encode()).hexdigest()
 p=root/(key+'.json')
 try:return json.loads(p.read_text('utf8'))
 except (OSError,ValueError):pass
 value=fn()
 try:er.save_json(p,value)
 except OSError:pass
 return value

def locate(x,y):
 # Normalized cross-correlation with local mean and energy. Reject silence,
 # periodic ambience, repeated takes and an isolated click over a long edit.
 n=len(y)
 if n<.32*RATE or len(x)<n:return
 y=y-y.mean()
 if y.std()<.001:return
 size=1<<(len(x)+n-2).bit_length()
 dots=np.fft.irfft(np.fft.rfft(x,size)*np.fft.rfft(y[::-1],size),size)[n-1:len(x)]
 def sums(a):
  c=np.r_[0.,np.cumsum(a)]
  return c[n:]-c[:-n]
 power=sums(x*x)-sums(x)**2/n
 score=dots/np.sqrt(np.maximum(power,1e-12)*np.dot(y,y))
 k=int(score.argmax());peak=float(score[k])
 if peak<.78 or power[k]<n*1e-6:return
 score[max(0,k-RATE//15):k+RATE//15+1]=0
 if score.max()>peak-.09:return
 parts=max(2,math.ceil(n/RATE/.65));good=0
 for a,b in zip(np.array_split(x[k:k+n],parts),np.array_split(y,parts)):
  if b.std()<.001:continue
  if a.std()<.0001 or np.corrcoef(a,b)[0,1]<.55:return
  good+=1
 if good>=2:return [k/RATE,round(peak,4)]

def chars(words):
 text=[];times=[]
 for a,b,t in words:
  s=''.join(re.findall(r'[\u3400-\u9fffA-Za-z0-9]',t.lower()))
  for i,ch in enumerate(s):
   text.append(ch);times.append(a+(i+.5)*(b-a)/len(s))
 return ''.join(text),times

def spoken(video,audio,begin,length):
 # Require a locally unique phrase, similar cadence and anchors on both sides.
 v,vt=chars(video);a,at=chars(audio)
 ids=[j for j,t in enumerate(at) if begin-.45<=t<=begin+length+.45]
 if not ids or not v:return
 q=a[ids[0]:ids[-1]+1]
 match=SequenceMatcher(None,q,v,autojunk=False).find_longest_match()
 phrase=q[match.a:match.a+match.size]
 if match.size<5 or v.find(phrase)!=v.rfind(phrase) or q.find(phrase)!=q.rfind(phrase):return
 pairs=[(at[ids[match.a+i]],vt[match.b+i]) for i in range(match.size)]
 local=[(t,z) for t,z in pairs if begin-.08<=t<=begin+length+.08]
 if len(local)<3 or local[0][0]>begin+.32 or local[-1][0]<begin+length-.32:return
 diff=np.array([z-t for t,z in pairs])
 if np.ptp(diff)>.105:return
 return float(begin+np.median(diff))

def base(w):
 return w.d/'studio'/'dialogue-cache-v1'

def transcripts(w,d,media,keys,notify,cache_only=False):
 tokens=df.load(d,'tokens') if (d/'tokens.json').exists() else {}
 root=base(w);jobs={};paths={};duration=0
 for k in dict.fromkeys(keys):
  m=media.get(k)
  if tokens.get(k) or not m or not m['sound'] or m['role']!='scene':continue
  try:p=root/('words-'+studio.media_key(Path(m['path']))+'.json')
  except OSError:continue
  try:tokens[k]=json.loads(p.read_text('utf8'));continue
  except (ValueError,OSError):pass
  if cache_only:continue
  if duration+m['secs']>240 or len(jobs)>=20:continue
  duration+=m['secs'];jobs[k]=m;paths[k]=p
 if jobs and (w.tools/'speech'/'vosk-model-small-cn-0.22').is_dir():
  notify('本地对白反查 · '+str(len(jobs))+' 条候选')
  try:
   with tempfile.TemporaryDirectory(dir=d) as tmp:
    tmp=Path(tmp);df.save(tmp,'listen',dict(items=jobs,tools=str(w.tools)))
    r=df.local_job([sys.executable,'-B',str(Path(df.__file__).resolve()),str(tmp/'listen.json')],cwd=w.tools/'speech',timeout=100,creationflags=getattr(df.sp,'CREATE_NO_WINDOW',0))
    if not r.returncode:
     for k,words in df.load(tmp,'tokens').items():
      tokens[k]=words
      if words:er.save_json(paths[k],words)
  except InterruptedError:raise
  except (OSError,ValueError,df.sp.TimeoutExpired):pass
 return tokens

def hints(w,d,media,ctx,notify,quick=False):
 if ctx['audioMode'] not in ('voice','auto'):return
 keys=df.load(d,'01全局导演').get('dialogue',[])
 words=(df.load(d,'tokens') if (d/'tokens.json').exists() else {}) if quick else transcripts(w,d,media,keys,notify)
 # Timed phrases for reverse lookup in the existing director request.
 ctx['dialogueIndex']={k:[[v[0][0],v[-1][1],''.join(t[2] for t in v)] for i in range(0,min(len(words[k]),96),6) if (v:=words[k][i:i+6])] for k in keys[:24] if words.get(k)}

def role(s):
 return re.sub(r'旁白|画外音|配音|\s','',s or '')

def compute(w,d,cfg,notify,deadline=None):
 quick=deadline is not None
 if cfg['audio'] not in ('voice','auto'):return
 final=df.load(d,'final')
 if 'dialogueSync' in final:return
 media=df.load(d,'media');ctx=df.visual_context(d,cfg);audio=ctx['audio']['clips']
 for lock in ctx['manual'].values():
  lock['src']=next((k for k,m in media.items() if m['key']==lock['key']),None)
 script={c['id']:c for c in ctx['script']}
 plan=final['cuts'];hz=fps();root=base(w)
 start=time.monotonic()
 def expired():return quick and time.monotonic()>=deadline
 @lru_cache(8)
 def pcm(k):
  m=media[k]
  if expired():raise TimeoutError()
  if m['secs']>600:return np.empty(0)
  p=df.local_job([sound.executable(w),'-nostdin','-v','error','-i',m['path'],'-vn','-ac','1','-ar',str(RATE),'-f','f32le','-'],timeout=min(2,max(.05,deadline-time.monotonic())) if quick else 16,creationflags=getattr(df.sp,'CREATE_NO_WINDOW',0))
  if p.returncode:raise ValueError('读音失败')
  return np.frombuffer(p.stdout,'<f4').astype(float)
 def match(k,a,begin,length):
  def calc():
   x=pcm(k);y=pcm(a)
   if not len(x) or not len(y):return
   i=round(begin*RATE);n=round(length*RATE)
   if i<0 or i+n>len(y)+RATE*.04:return
   clip=y[i:i+n]
   found=locate(x,clip)
   if quick or found or length<1.15:return found
   # Edits may contain a brief internal sound effect or boundary fade.
   # Require independent, unique peaks near both ends with the same shift.
   left=locate(x,clip[:int(.46*RATE)])
   if not left:return
   tail=len(clip)-int(.46*RATE)
   right=locate(x,clip[tail:])
   if right and abs(right[0]-tail/RATE-left[0])<.012 and min(left[1],right[1])>.90:
    return [left[0],min(left[1],right[1])]
  try:
   return cached(root,['wave3',studio.media_key(Path(media[k]['path'])),studio.media_key(Path(media[a]['path'])),round(begin,5),round(length,5)],calc)
  except InterruptedError:raise
  except (OSError,ValueError,df.sp.TimeoutExpired):return
 proposals={};pending={};results={};hard=set();known=set(df.load(d,'01全局导演').get('dialogue',[]))
 def fit(k,off,n):
  return 0<=off and off+n<=math.floor(media[k]['secs']*hz+.001)
 def propose(i,sec,method,confidence=None,source=None):
  r=plan[i];k=source or r['src'];off=round(sec*hz);n=r['b']-r['a']
  if not fit(k,off,n):return False
  proposals[i]=(off,method,confidence,k)
  return True
 for i,r in enumerate(plan):
  k=r['src'];m=media[k];row=script.get(r['shot'],{})
  if r['shot'] in cfg.get('locks',{}) or m['role']!='scene' or m['still']:continue
  c=next((v for v in audio if v['a']<=r['a'] and v['b']>=r['b']),None)
  if r.get('fixedAV') or c and c.get('action') or r.get('screen') in ('insert','reaction'):continue
  talk=r.get('screen')=='talk' or (not r.get('screen') and (k in known or re.search('口型|对话|讲话|主持人|负责人|说话|反问|接答|讲解',r['why'])))
  same=c and c['src']==k
  if not (talk or same or (not r.get('screen') and m['sound'] and row.get('line'))):continue
  if i%5==0:notify('本地音画定位 · '+str(i+1)+' / '+str(len(plan)))
  if talk:hard.add(i)
  if not c:
   if talk:results[i]='跨录音切点'
   continue
  a=c['src'];begin=c['begin']+(r['a']-c['a'])/hz;length=(r['b']-r['a'])/hz
  if same and propose(i,begin,'同源'):continue
  if expired() or time.monotonic()-start>55:
   if talk:results[i]='本地分析超时'
   continue
  hit=match(k,a,begin,length) if m['sound'] else None
  if hit and propose(i,hit[0],'波形',hit[1]):continue
  if talk:
   # Only consider the director's own alternate takes, never a global
   # soundtrack match to an unrelated scene.
   for other in re.findall(r'V[0-9]+',r.get('alternates',''))[:1 if quick else 3]:
    if expired():break
    alt=media.get(other)
    if not alt or other==k or alt['role']!='scene' or not alt['sound'] or alt['still']:continue
    h=match(other,a,begin,length)
    if h and h[1]>=.90 and propose(i,h[0],'备选波形',h[1],other):break
   if i not in proposals:pending[i]=(k,a,begin,length)
 words=transcripts(w,d,media,[v[0] for v in pending.values()],notify,cache_only=quick) if pending and not expired() else {}
 for i,(k,a,begin,length) in pending.items():
  if expired():results[i]='快速匹配到时';continue
  t=spoken(words.get(k,[]),words.get(a,[]),begin,length)
  if t is not None and propose(i,t,'逐词估计'):continue
  results[i]='无可靠对白锚点'
 # Propagate a stable shift across contiguous same-take fragments only.
 for i,(k,a,begin,length) in pending.items():
  if i in proposals or length>1.1:continue
  starts=[]
  if i-1 not in proposals or i+1 not in proposals:continue
  source=proposals[i-1][3]
  if source!=k and source not in re.findall(r'V[0-9]+',plan[i].get('alternates','')):continue
  for j in (i-1,i+1):
   if proposals[j][3]!=source or proposals[j][1] not in ('波形','备选波形'):continue
   if not any(c['src']==a and c['a']<=min(plan[j]['a'],plan[i]['a']) and c['b']>=max(plan[j]['b'],plan[i]['b']) for c in audio):continue
   starts.append(proposals[j][0]+plan[i]['a']-plan[j]['a'])
  if len(starts)==2 and starts[0]==starts[1] and propose(i,starts[0]/hz,'相邻双锚',source=source):results.pop(i,None)
 for i in hard:
  r=plan[i];who=role(r.get('speaker'));expected=role(script.get(r['shot'],{}).get('role'))
  if who and expected and who not in expected and expected not in who and who not in ('未知','多人','双人'):
   proposals.pop(i,None);results[i]='人物角色不一致'
 # Reserve all unchanged footage. A correction never displaces an unrelated cut.
 def span(i,k=None,off=None):
  r=plan[i];x=r['off'] if off is None else off
  return (k or r['src'],x,x+r['b']-r['a'])
 def conflict(p,q):
  return p[0]==q[0] and max(p[1],q[1])<min(p[2],q[2])
 reserved=[span(i) for i in range(len(plan))]
 def free(i,p):
  return all(j==i or not conflict(p,q) for j,q in enumerate(reserved))
 def cover(i):
  r=plan[i];k=r.get('cover','');sec=r.get('coverIn',-1)
  if k not in media or k==r['src'] or not isinstance(sec,(int,float)) or sec<0:return False
  m=media[k];off=round(sec*hz)
  if m['role']!='scene' or m['still'] or not Path(m['path']).is_file() or not fit(k,off,r['b']-r['a']):return False
  p=span(i,k,off)
  if not free(i,p) or any(conflict(p,span(j,k=v[3],off=v[0])) for j,v in proposals.items() if j!=i):return False
  reserved[i]=p;return True
 for i in results:cover(i)
 # Commit mutually compatible movements together, including chains of adjacent cuts.
 moves={i:span(i,k=v[3],off=v[0]) for i,v in proposals.items()}
 while moves:
  drop=set()
  for i,p in moves.items():
   for j,old in enumerate(reserved):
    if i==j or not conflict(p,moves.get(j,old)):continue
    if j not in moves:drop.add(i)
    else:
     def rank(t):return (proposals[t][1]=='同源',proposals[t][1] in ('波形','备选波形'),proposals[t][2] or 0,-t)
     drop.add(min((i,j),key=rank))
  if not drop:break
  for i in drop:
   moves.pop(i);results[i]='源区间冲突'
   if i in hard:cover(i)
 for i,p in moves.items():reserved[i]=p
 log=[];count=changed=covered=0;uncertain=[]
 for i,r in enumerate(plan):
  k,off,_=reserved[i];old=r['off'];src=r['src'];score=None
  if i in moves:
   _,method,score,_=proposals[i];count+=1;changed+=int(off!=old or k!=src)
   if method in ('逐词估计','相邻双锚'):uncertain.append(r['shot'])
  elif k!=src:method='遮挡';covered+=1
  elif i in results:method='保留待核';uncertain.append(r['shot'])
  else:continue
  diff=off-old
  note=method+(' · '+results[i] if i in results else '')
  if k!=src:r['why']={'备选波形':'备选原声与当前台词波形匹配','相邻双锚':'前后同源波形连续，中间短句按相邻位置估计'}.get(method,'对白待核，使用导演指定的非讲话画面')
  elif diff or i in results:r['why']=re.sub('口型连续|口型同步|口型吻合','人物连续',r['why'])
  r.update(src=k,off=off,offset=off/hz,syncNote=note)
  log.append(dict(index=i+1,shot=r['shot'],before=[src,old],after=[k,off],method=method,score=score,reason=results.get(i,'')))
 # Validate the actual frame plan without changing A1, the timeline or manual locks.
 checked=df.validate(plan,ctx,media)
 if any((x['a'],x['b'],x['off'])!=(y['a'],y['b'],y['off']) for x,y in zip(checked,plan)):raise ValueError('复算边界不同')
 summary=f'对白定位 {count} 段 · 调整 {changed} · 遮挡 {covered} · 待核 {len(uncertain)}'
 if uncertain:summary+='（'+'、'.join(uncertain[:12])+('…' if len(uncertain)>12 else '')+'）'
 final['dialogueSync']=summary
 return final,dict(summary=summary,entries=log)

def align(w,d,cfg,notify):
 if cfg.get('mode','quick')!='quick':
  result=compute(w,d,cfg,notify)
 else:
  # Only the caller can publish a plan. A late result cannot change a sequence.
  stop=budget.cancel_event.get()
  end=time.monotonic()+QUICK_WAIT
  future=Future()
  def worker():
   try:future.set_result(compute(w,d,cfg,lambda msg:None,end-1.5))
   except Exception as e:future.set_exception(e)
  threading.Thread(target=copy_context().run,args=(worker,),daemon=True).start()
  while not future.done():
   if stop and stop.is_set():raise InterruptedError()
   left=end-time.monotonic()
   if left<=0:raise TimeoutError()
   time.sleep(min(.05,left))
  if stop and stop.is_set():raise InterruptedError()
  result=future.result()
 if result:
  final,report=result
  try:df.save(d,'dialogue-report',report)
  except OSError:pass
  df.save(d,'final',final)

def run(w,d,cfg,notify):
 if cfg['audio'] not in ('voice','auto'):return
 try:
  notify('快速对白匹配 · 最多等待 10 秒，存疑不暂停' if cfg.get('mode','quick')=='quick' else '本地对白定位 · 对比原声和 A1')
  align(w,d,cfg,notify)
 except InterruptedError:raise
 except Exception as e:
  # No writes to final until all checks pass. Preserve the accepted director plan.
  final=df.load(d,'final')
  final['dialogueSync']='快速匹配到时 · 沿用原剪点，待核' if isinstance(e,TimeoutError) else '本地对白定位未完成，沿用原剪点 · '+type(e).__name__
  df.save(d,'final',final)

