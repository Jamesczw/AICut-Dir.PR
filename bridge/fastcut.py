"""Deterministic gap handling, no additional model call on the fast path."""
import re,copy
from pathlib import Path
import studio
from clockrate import fps,rate,dims
from workflow import check

def black(w,d,media,n,frames,sync):
 key='BLACK'+str(n);p=(d/('待补画面-'+str(n)+'.mp4')).resolve()
 width,height=dims()
 audio=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-c:a','aac'] if sync else ['-an']
 studio.encode(w,'-y','-f','lavfi','-i',f'color=black:size={width}x{height}:rate={rate()}',*audio,'-t',str((frames+2)/fps()),'-c:v','libx264','-preset','ultrafast','-threads',2,'-pix_fmt','yuv420p',p)
 studio.generated(w,p)
 media[key]=dict(path=str(p),key=studio.media_key(p),role='placeholder',still=False,secs=(frames+2)/fps(),sound=sync)
 return key

def normalize(w,d,ans,ctx,media,notify):
 import director_flow as df
 rows=copy.deepcopy(ans['cuts']);total=ctx['audio']['total'];ids=[r['id'] for r in ctx['script']]
 locks=ctx['manual'];sync=ctx.get('audioMode')=='sync'
 check(total>=5 and ids,'缺少有效声音时长或分镜，请核对脚本')
 end=next((r for r in ctx['audio']['clips'] if media[r['src']]['role']=='ending' and r['b']==total),None)
 limit=end['a'] if end else total
 keep=[];issues=[];seen={};last=0
 for r in rows:
  b=min(limit,round(r['until']*fps()))
  if b-last<5:
   check(r['shot'] not in locks,'手选镜头的时间冲突，请调整后再剪')
   issues.append(str(r['shot'])+' 无可用时间区间，已合并至邻镜')
   continue
  if 0<limit-b<5:b=limit
  keep.append(dict(r,until=b/fps()));last=b
  if b==limit:break
 if last<limit:
  keep.append(dict(shot=keep[-1]['shot'] if keep else ids[0],src='GAP',offset=0,until=limit/fps(),why='缺少画面，保留配音时间',alternates=''))
 if end:
  sid=next((r['shot'] for r in reversed(rows) if r['src']==end['src'] and r['shot'] in ids),ids[-1])
  tail=next((r for r in reversed(rows) if r['src']==end['src'] and r['shot']==sid),dict(why='片尾原声同步',alternates=''))
  keep.append(dict(tail,shot=sid,src=end['src'],offset=end['begin'],until=total/fps()))
 # Reserve valid later cuts before moving an earlier invalid in-point.
 future={};start=0
 for index,item in enumerate(keep,1):
  b=round(item['until']*fps());key=item['src'];off=round(item['offset']*fps())
  m=media.get(key)
  if m and not m['still'] and off>=0 and off+b-start<=round(m['secs']*fps()):
   future.setdefault(key,[]).append((index,off,off+b-start))
  start=b
 last=0
 for i,r in enumerate(keep,1):
  b=round(r['until']*fps());length=b-last;sid=r['shot']
  check(sid in ids,'镜号与脚本不一致 '+sid)
  k=r['src'];m=media.get(k);off=round(r['offset']*fps())
  label=f'{sid} · {studio.timeline_code(last)}'
  if sid in locks:
   k=locks[sid]['src'];off=locks[sid]['off'];m=media.get(k)
  cause=''
  if not m or m['role']=='sound' or not Path(m['path']).is_file():cause='缺少合适画面'
  elif sync and not m['sound']:cause='没有同期声'
  elif m['still']:off=0
  elif round(m['secs']*fps())<length:cause='源片长度不足'
  else:
   cap=round(m['secs']*fps())
   safe=max(0,min(off,cap-length))
   if safe!=off or any(x<off+length and y>off for x,y in seen.get(k,[])):
    reserved=seen.get(k,[])+[(x,y) for j,x,y in future.get(k,[]) if j>i]
    available=[p for p in [safe,0,cap-length]+[y for x,y in reserved]+[x-length for x,y in reserved] if 0<=p<=cap-length and all(p>=y or p+length<=x for x,y in reserved)]
    if available:
     safe=min(available,key=lambda p:abs(off-p))
     issues.append(label+' 入点冲突，已调整至未使用区间')
    else:cause='没有可用的独立源区间'
   off=safe
  if not cause and any(m['still'] or min(y,off+length)>max(x,off) for x,y in seen.get(k,[])):cause='重复源区间'
  if cause:
   check(sid not in locks and not (end and b==total),label+' 手选或片尾素材冲突，请人工处理')
   notify('准备可替换黑场 · '+label)
   k=black(w,d,media,i,length,sync);off=0
   issues.append(label+' '+cause+'，黑场 '+str(round(length/fps(),2))+' 秒')
   r['why']='待补画面 · '+cause+' · '+r['why']
  seen.setdefault(k,[]).append((off,off+length))
  r.update(src=k,offset=off/fps());last=b
 plan=df.validate(keep,ctx,media)
 df.save(d,'media',media)
 df.save(d,'visual',dict(cuts=plan,warnings=ans.get('warnings',''),issues=issues))
 return plan

def finish(d,cfg,notify):
 import director_flow as df
 v=df.load(d,'visual');plan=v['cuts'];notes=v.get('issues',[])[:]
 warning=v.get('warnings','').strip()
 if warning and warning not in ('无','无。','无风险','无异常','无待补素材'):notes.append(warning)
 if cfg.get('mode')=='focus':
  query=dict(suspects=notes,clips=[[r['shot'],r['src'],r['why'][:70]] for r in plan],audio=df.load(d,'audio')['notes'])
  result=df.ask(d,'重点检查','只检查明确的素材疑问或语义缺口，不复评风格或时长，不重排。无问题 summary 留空。',query,dict(summary='string'),[],notify)
  if result['summary']:notes.append(result['summary'])
 df.save(d,'tracks',df.audio_rows(d,cfg['audio'],plan))
 df.save(d,'final',dict(cuts=plan,review='重点检查一次' if cfg.get('mode')=='focus' else '快速铺排 · 未执行创作复核',alerts=notes,passed=not notes))

def decision(d):
 import director_flow as df
 v=df.load(d,'visual');final=df.load(d,'final')
 quick=df.load(d,'meta').get('config',{}).get('mode','quick')=='quick' if (d/'meta.json').exists() else True
 def sync_note(t):
  return quick and re.search(r'口[型形]|嘴[型形]|唇[形音动]|对嘴|声画不同步|音画.{0,6}(?:同步|错位|偏移)|lip[ -]?sync',t,re.I) and not re.search('黑场|缺镜|缺画面|缺少素材|素材缺失|离线|时间轴已|轨道冲突|手选|文件损坏',t)
 issues=[t for t in v.get('issues',[]) if not sync_note(t)]
 audio=df.load(d,'audio')
 if audio.get('issues'):issues.append('声音将使用有效录音段，跳过无效段：'+'、'.join(audio['issues']))
 warning=v.get('warnings','').strip()
 if warning and warning not in ('无','无。','无风险','无异常','无待补素材'):
  for sentence in re.split('[。；\n]',warning):
   if sync_note(sentence):continue
   if re.search('转写|听不清|核听|预估时长|预计时长|识别不清|读音',sentence) and not re.search('缺镜|缺画面|画面不|缺少素材|错配',sentence):continue
   if sentence.strip():issues.append(sentence.strip())
 if final['review']=='重点检查一次':issues.extend(final['alerts'])
 if (d/'layerProblem.json').exists():issues.append(df.load(d,'layerProblem'))
 if (d/'hold.json').exists():issues.append(df.load(d,'hold')['reason'])
 return list(dict.fromkeys(issues))

def sound_plan(ans,media,speech):
 # Keep only distinct playable portions. Never stretch dialogue to meet a target.
 clips=[];total=0;issues=[]
 for c in ans['clips']:
  k=c['src'];m=media.get(k)
  if not m or not m['sound'] or (k not in speech and m['role']!='ending'):
   issues.append(k+' 缺失或无声');continue
  a=max(0,c['begin']);b=min(m['secs'],c['end'])
  if b-a<=.12 or any(r['src']==k and min(r['end'],b)-max(r['begin'],a)>.025 for r in clips):
   issues.append(k+' 重复或无效录音');continue
  if a!=c['begin'] or b!=c['end']:issues.append(k+' 已截到有效录音边界')
  n=round((b-a)*fps())
  clips.append(dict(c,begin=a,end=b,a=total,b=total+n));total+=n
 check(0<total<=fps()*3600,'无可用配音或超出时长上限，请补充录音或检查目录')
 return dict(clips=clips,total=total,notes=ans['notes'],issues=issues)
