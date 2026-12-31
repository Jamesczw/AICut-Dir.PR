from clockrate import fps,samples,dims,rate
"""Script turns, explicit per-character voice bindings and frame-accurate A1."""
import re,math,wave,uuid
from pathlib import Path
from workflow import check
import voiceclone,astra,direct

def name(v):
 v=re.sub(r'[\s【】\[\]（）()]','',v or '')
 v=re.sub(r'(旁白|画外音|独白|VO)$','',v,flags=re.I)
 return '' if v in ('对白','台词','画面','解说','解说词','配音') else v[:32]
def prefix(v):
 m=re.match(r'^\s*([^:：，。？！、\n]{1,18})[:：]',v or '')
 return name(m[1]) if m else ''
def turns(s):
 shots=s['shots'];known=[]
 def raw(c):return name(c.get('role')) or prefix(c['original'])
 for c in shots:
  r=raw(c)
  if r and r not in ('合声','合说','齐声','合','两人','双人','众人') and r not in known:known.append(r)
 def canonical(r):
  more=[k for k in known if k==r+'人']
  return more[0] if len(more)==1 else r
 known=list(dict.fromkeys(map(canonical,known)))
 for c in shots:
  if 'turns' in c:continue
  rows=[];c['turns']=rows
  r=canonical(raw(c));desc=c['desc']
  shared=r in ('合声','合说','齐声','合','两人','双人','众人') or (not r and re.search('同屏号召|共同|齐声|合说|并肩.*邀请|异口同声',desc))
  if shared:r=''
  people=[k for k in known if k in desc]
  group=(people or known) if shared else []
  def push(key,v,roles):
   if v.strip():rows.append(dict(field=key,text=v.strip(),roles=list(roles),note=c.get('note','')))
  # Keep distinct dialogue turns even when a spreadsheet cell contains many speakers.
  original=c.get('dialogSource') or c['original']
  parts=list(re.finditer(r'(?:^|[\n。！？；]\s*|[ \t]+)([^\s，。！？；：:]{1,14})[：:]',original))
  if len(parts)>1 and not c.get('dialogEdited'):
   for i,m in enumerate(parts):
    end=parts[i+1].start(1) if i+1<len(parts) else len(original)
    push('line',original[m.end():end],[canonical(name(m[1])) or '旁白'])
  else:
   fallback=r or name(c.get('aiRole')) or (people[0] if len(people)==1 and c['line'] else '旁白')
   push('line',c['line'],group or [fallback])
   if c['voice'].strip()!=c['line'].strip():
    push('voice',c['voice'],group or [fallback if not c['line'] else '旁白'])
 return [dict(**t,key=f'{i}.{j}',shot=c['id'],index=i) for i,c in enumerate(shots) for j,t in enumerate(c['turns'])]
def roles(s):return list(dict.fromkeys(r for t in turns(s) if t['text'].strip() for r in t['roles']))
def view(w,s,out):
 out['voiceHistory']={k:[dict(r,sample=w.register(r['path'])) for r in v if r.get('path')] for k,v in s.get('voiceHistory',{}).items()}
 out['voiceCoverage']=[list(direct.frames(r)) for r in getattr(w,'clips',[]) if r[0]=='A1']
 out['voiceResults']={k:dict(r,sample=w.register(r['path']) if r.get('path') else None) for k,r in s.get('voiceResults',{}).items()}
 out['dialogue']=turns(s);out['roles']=list(dict.fromkeys(r for t in out['dialogue'] for r in t['roles']))
 out['bindings']={k:dict(name=v['refName'],engine=v['engine'],sample=w.register(v['preview'])) for k,v in s.get('bindings',{}).items() if k in out['roles'] and Path(v['preview']).is_file()}
def edit(s,changes):
 allowed={t['key'] for t in turns(s)}
 for row in changes:
  check(row['key'] in allowed,'台词已变化，请刷新')
  i,j=map(int,row['key'].split('.'));c=s['shots'][i];t=c['turns'][j]
  if t['text']!=row['text'] or t['note']!=row['note'] or t['roles']!=[p.strip() for p in re.split('[、+＋]',row['roles']) if p.strip()]:t['modified']=True;c['impact']=['配音','字幕','镜头时长','相邻剪点']
  rr=list(dict.fromkeys(x.strip() for x in re.split('[、+＋]',row['roles']) if x.strip()))
  check(rr and all(len(r)<=32 for r in rr) and len(rr)<=12 and len(row['text'])<=3000 and len(row['note'])<=2500,'请检查角色名称、台词和读音说明')
  t.update(roles=rr,text=row['text'],note=row['note'])
  for k in ('line','voice'):c[k]='\n'.join(a['text'] for a in c['turns'] if a['field']==k)
  c['note']=c['turns'][0]['note']
def bind(s,x):
 role=x['role']
 check(role in roles(s) and s.get('preview') and Path(s['preview']).is_file(),'请先克隆声音并选择角色')
 check(x['engine']==s['engine']=='qwen' and x['refText']==s['refText'],'请先按最新样声重新克隆')
 s.setdefault('bindings',{})[role]={k:s[k] for k in ('engine','refName','reference','refText','preview')}
def slot(s,t,data):
 c=s['shots'][t['index']];a,b=c['start'],c['end']
 peers=[r for r in turns(s) if r['index']==t['index'] and r['text'].strip()]
 old=s.get('voiceResults',{}).get(t['key'],{})
 if len(peers)==1 and c.get('dialogueRange'):
  first,last=c['dialogueRange']
  # A line may span several V1 cuts. Never extend beyond its live shot group.
  group=[]
  for part in s['shots'][t['index']:]:
   if not c.get('sourceShot') or part.get('sourceShot')!=c['sourceShot']:break
   group.append(part)
  if group and a==first and group[-1]['end']==last and all(i['end']==j['start'] for i,j in zip(group,group[1:])):
   b=last
 if len(peers)>1:
  matches=[r for r in data if r[0]=='A1' and r[6]==old.get('placed') and a<=direct.frames(r)[0]<direct.frames(r)[1]<=b]
  if len(matches)==1:return direct.frames(matches[0])
  clips=sorted(direct.frames(r) for r in data if r[0]=='A1' and a<=direct.frames(r)[0]<direct.frames(r)[1]<=b)
  if len(clips)==len(peers) and all(v[1]<=q[0] for v,q in zip(clips,clips[1:])):
   return clips[[p['key'] for p in peers].index(t['key'])]
  raise ValueError('同镜多句，需手动指定单句位置')
 contained=[direct.frames(r) for r in data if r[0]=='A1' and a<=direct.frames(r)[0]<direct.frames(r)[1]<=b]
 if len(contained)==1:return contained[0]
 return a,b

def place(w,h,data,r,a,b,manual=False):
 import studio
 check('DIALOG1' in h,'请重开扩展加载单句桥接')
 check(0<=a<b,'无效语句时间')
 occupied=[direct.frames(v) for v in data if v[0]=='A1' and direct.frames(v)[0]<b and direct.frames(v)[1]>a]
 check(not occupied or occupied==[(a,b)],'A1 有跨界或多个片段，请先在 Pr 切分或腾空单句区间')
 f=Path(r['path'])
 check(f.is_file() and studio.media_key(f)==r['stamp'],'候选文件已变化')
 with wave.open(str(f)) as wav:ratio=wav.getnframes()/wav.getframerate()*48000/samples(a,b)
 if 1.05<ratio<=1.15 and r.get('fit',True):
  import numpy as np
  with wave.open(str(f)) as wav:y=np.frombuffer(wav.readframes(wav.getnframes()),'<i2')
  active=np.flatnonzero(np.abs(y.astype('i4'))>160)
  if len(active):
   left=max(0,active[0]-2400);right=min(len(y),active[-1]+4801)
   if right-left<len(y):
    f=f.with_name(uuid.uuid4().hex+'.wav')
    with wave.open(str(f),'wb') as wav:
     wav.setparams((1,2,48000,0,'NONE','NONE'));wav.writeframes(y[left:right].tobytes())
    ratio=(right-left)/samples(a,b)
 check(ratio<=1 or r.get('fit',True) or manual,'关闭了自动适配，已保留候选')
 check(ratio<=1.15,'新配音过长，请调整时间区间后手动替换')
 out=f.with_name(uuid.uuid4().hex+'.wav')
 af='aresample=48000,'+(f'atempo={min(1.15,ratio*1.005)},' if ratio>1 else '')+f'apad,atrim=end_sample={samples(a,b)}'
 studio.encode(w,'-i',f,'-af',af,'-ar',48000,'-ac',1,'-c:a','pcm_s16le',out)
 with wave.open(str(out)) as wav:check(wav.getnframes()==samples(a,b),'长度不符，保留原声')
 direct.put(w,h,[('A1',a,b,out)],data)
 import caption_sources
 caption_sources.remember(w,out,r.get('text',''))
 r.update(applied=r['stamp'],placed=str(out),start=a,end=b,status='已替换' if occupied else '已铺排',pending=False)

def remember(s,k,r):
 if not r.get('path'):return
 history=s.setdefault('voiceHistory',{}).setdefault(k,[])
 history[:]=[dict(r)]+[v for v in history if v['stamp']!=r['stamp']]
 history[:]=[v for i,v in enumerate(history) if i<3 or v['stamp']==r.get('applied')]

def manual(w,s,x):
 import timeline
 r=s['voiceResults'][x['turn']]
 candidate=next((v for v in s.get('voiceHistory',{}).get(x['turn'],[]) if v['stamp']==x['stamp']),r)
 check(candidate.get('stamp')==x['stamp'],'请刷新候选')
 h,data,info=timeline.read(w,s,'voiceFile',x['target'])
 a,b=x['start'],x['end']
 check(type(a)==type(b)==int and info['first']<=a<b<=info['last'],'请选择片内区间')
 check(x.get('confirm') is True or x["stamp"]==r.get("stamp"),'请确认采用历史版本')
 temp=dict(candidate);place(w,h,data,temp,a,b,True)
 remember(s,x['turn'],r)
 s['voiceResults'][x['turn']]=temp;remember(s,x['turn'],temp)
 return '已采用单句配音，其他片段保留'

def generate(w,s,target,selected,auto=True,variants=1,local=False):
 import voice_pool
 check(type(variants)==int and 1<=variants<=3,'一次最多三个版本')
 for i in range(variants):
  if voice_pool.stopped():break
  message=batch(w,s,target,selected,auto and variants==1,local)
  if voice_pool.stopped():break
  selected=[k for k in selected if not s['voiceResults'][k].get('lastError') and s['voiceResults'][k].get('path')]
  if not selected:break
 if voice_pool.stopped():return '已中止，完成的候选已保留。'
 return message if variants==1 else f'生成 {i+1} 轮，逐句查看历史版本及失败项，未写入序列。'

def batch(w,s,target,selected,auto,local):
 import voice_desk,voice_pool
 import studio,timeline
 check(isinstance(selected,list) and selected and (target or not auto),'请勾选台词并确认时间轴')
 allrows=turns(s)
 rows=[t for t in allrows if t['key'] in selected and t['text'].strip()]
 check(len(rows)==len(set(selected)),'所选台词为空或已变更，请重新勾选')
 if auto:h,data,_=timeline.read(w,s,'voice',target)
 else:
  h=[];data=getattr(w,'clips',[])
  for t in rows:
   c=s['shots'][t['index']]
   c.setdefault('start',0);c.setdefault('end',c['start']+round(c.get('dur',3)*fps()))
 prefs=s.get('voiceSettings',{})
 results=s.setdefault('voiceResults',{})
 folder=studio.folder(w)/uuid.uuid4().hex;folder.mkdir()
 todo=[(t,r,dict(line=t['text'],voice='',note='角色 '+r+'，'+prefs.get(r,{}).get('preset','')+'，'+prefs.get(r,{}).get('direction','')+'，'+t['note'])) for t in rows for r in t['roles']]
 if not local:
  studio.progress='Agent 正在分析所选台词的语速与重音…'
  try:astra.casting(dict(shots=[c for t,r,c in todo],autoStyle=s['style']))
  except (ValueError,InterruptedError,RuntimeError,TimeoutError):pass
 clips={};errors={}
 for actor in dict.fromkeys(r for t,r,c in todo):
  items=[(t,c) for t,r,c in todo if r==actor]
  try:
   if voice_pool.stopped():break
   bind=s.get('bindings',{}).get(actor)
   check(bind and all(Path(bind[k]).is_file() for k in ('preview','reference')),actor+' 尚未绑定有效音色')
   rendered=voiceclone.produce(w,dict(bind,shots=[c for t,c in items],actor=actor,settings=prefs.get(actor,{}),lexicon=voice_desk.lexicon(s)))
   for (t,c),f in zip(items,rendered):
    if f:clips.setdefault(t['key'],[]).append(f)
  except Exception as e:
   for t,c in items:errors[t['key']]=str(e)[:150]
 success=0;halt=False;original=list(data);cursor={}
 for t in rows:
  k=t['key'];c=s['shots'][t['index']]
  old=results.get(k,{})
  if voice_pool.stopped() and not clips.get(k):continue
  r=dict(fit=all(prefs.get(role,{}).get('fit',True) for role in t['roles']),applied=old.get('applied') or (old.get('stamp') if old.get('placed') and not old.get('pending') else None),text=t['text'],start=c['start'],end=c['end'],pending=True,placed=results.get(k,{}).get('placed'))
  try:
   files=clips.get(k,[])
   check(files and len(files)==len(t['roles']),errors.get(k,'未收到完整配音'))
   src=folder/(k+'.wav')
   if len(files)>1:studio.encode(w,*[x for f in files for x in ('-i',f)],'-filter_complex',f'amix=inputs={len(files)}:duration=longest','-ar',48000,'-ac',1,'-c:a','pcm_s16le',src)
   else:studio.encode(w,'-i',files[0],'-ar',48000,'-ac',1,'-c:a','pcm_s16le',src)
   with wave.open(str(src)) as wav:r['seconds']=round(wav.getnframes()/48000,3)
   r.update(path=str(src),stamp=studio.media_key(src))
   remember(s,k,old)
   if not auto or voice_pool.stopped():
    r['status']='待试听 · 未写入'
    try:r['start'],r['end']=slot(s,t,data)
    except ValueError:r['status']='同镜多句，请指定单句区间'
    results[k]=r;remember(s,k,r);continue
   peers=[v for v in allrows if v['index']==t['index'] and v['text'].strip()]
   if len(peers)>1 and all(p['key'] in selected for p in peers) and not any(v[0]=='A1' and direct.frames(v)[0]<c['end'] and direct.frames(v)[1]>c['start'] for v in original):
    a=cursor.get(t['index'],c['start']);b=a+math.ceil(r['seconds']*fps())
    cursor[t['index']]=b
    check(b<=c['end'],'同镜剩余时间不足，已保留候选')
   else:a,b=slot(s,t,data)
   r.update(start=a,end=b)
   check(not halt,'请核对当前序列后手动采用')
   check(not voice_pool.stopped(),'已中止，保留候选')
   place(w,h,data,r,a,b);data=list(w.clips);success+=1;c['turns'][int(k.split('.')[1])]['modified']=False
  except Exception as exc:
   r['status']=str(exc)[:170] or '生成失败'
   if not r.get('path') and results.get(k,{}).get('path'):
    results[k]['lastError']=r['status'];continue
   if not auto:results[k]=r;continue
   try:
    now,live=direct.current(w)
    if timeline.signature(h,data)!=timeline.signature(now,live):halt=True
   except Exception:halt=True
  results[k]=r;remember(s,k,r)
 if voice_pool.stopped():return '已中止，完成的候选已保留。'
 if not auto:
  failed=sum(bool(results[t['key']].get('lastError') or not results[t['key']].get('path')) for t in rows)
  return f'生成 {len(rows)-failed} 句候选，{failed} 句失败。未写入序列。'
 return f'已选 {len(rows)} 句，已写入 {success} 句，待处理 {len(rows)-success} 句 · 未选台词保留'
