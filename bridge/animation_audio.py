"""Animation cue ledger scoped to the active sequence. Missing Foley never rolls back picture."""
import re,json,uuid,os
from pathlib import Path
from clockrate import fps
from project_chat import save
SOUNDS={'点击':'点击|鼠标|click|tap','输入':'键盘|打字|typing|keyboard','通知':'通知|消息|提示音|message|notify|notification','弹出':'弹出|气泡|pop','滑动':'滑动|转场|掠过|whoosh|swipe','冲击':'冲击|撞击|重击|impact|hit','揭晓':'揭晓|标志|logo|reveal','数字':'计数|滴答|tick'}
def events(kind,v,n,spec=None):
 import commercial as cm
 if n<2 or v.get('循环'):return []
 stages=[k for k in sorted(v) if re.match(r'^\d+·',k) and (v[k] or (isinstance((spec or {}).get('asset'),dict) and spec['asset'].get(k[0])))]
 stages=stages or ['0·'+kind]
 weights=[max(.01,float(v.get('权重'+k[0],1))) for k in stages]
 out=[];start=0
 for k,weight in zip(stages,weights):
  key=k[2:];dur=(n-1)*weight/sum(weights)
  cue={'桌面多窗口':[(.18,'弹出'),(.56,'点击')],'消息通知':[(.18,'通知')],'聊天对话':[(.16,'弹出'),(.52,'通知')],'光标拖拽':[(.2,'点击'),(.74,'点击')],'软件操作演示':[(.35,'点击'),(.72,'弹出')],'搜索框输入':[(.16,'输入'),(.8,'点击')],'UI 操作演示':[(.45,'点击')],'操作':[(.45,'点击')],'入口':[(.45,'点击')],'品牌揭晓':[(.26,'揭晓')],'数字冲击':[(.35,'冲击')],'数据叙事动画':[(.12,'数字')],'商业卡片展示':[(.16,'弹出')],'wipe':[(.28,'滑动')],'高张力动态文字':[(.19,'冲击')]}.get(key)
  if not cue:
   label=next((t for pat,t in [('转场|穿越|飞入|滑动|推近','滑动'),('揭晓|定版|品牌|标志|logo','揭晓'),('数字|数据|counter','数字'),('弹出|气泡|弹簧|pop','弹出')] if re.search(pat,key,re.I)),None)
   cue=[(.18,label)] if label else []
  for t,event in cue:
   z=t/max(.05,float(v.get('动画速度',1)))
   if z>1:continue
   at=round(start+dur*(1-z if v.get('反向') else z))
   out.append((at,event))
  start+=dur
 return sorted(set(out))[:12]
def ledger(w):
 f=w.d/'animation-events.json'
 return f,json.loads(f.read_text('utf8')) if f.exists() else []
def schedule(w,file,lane,a,b,kind,p,spec=None):
 try:
  cues=events(kind,p,b-a,spec)
  if not cues:return ''
  f,rows=ledger(w)
  for offset,event in cues:
   rows.append(dict(id=uuid.uuid4().hex,video=str(file),lane=lane,start=a,end=b,at=a+offset,event=event,status='待匹配'))
  save(f,rows)
  return ' · '+run(w,[r['id'] for r in rows[-len(cues):]])['message']
 except Exception:return ' · 画面已保留，音效待检查'
def run(w,ids=None,preview=False,agent=False):
 import direct,studio,sound,contexts
 f,rows=ledger(w)
 if preview:return dict(items=[{k:v[k] for k in ('id','at','event','status')} for v in rows[-80:]])
 bank=[]
 try:
  book=w.ledger();ver=book['version'] if book['stage']==7 else book['approved'].get('7','panel-audio')
  for key in dict.fromkeys([ver,'panel-audio']):
   path=w.d/'sound'/key/'bank.json'
   if path.exists():bank.extend(json.loads(path.read_text('utf8')).get('items',[]))
 except (KeyError,ValueError,OSError):pass
 suggested={};notice=''
 if agent and ids:
  import astra
  events=sorted(set(v['event'] for v in rows if v['id'] in ids and not v.get('placed') and not v.get('uncertain')))
  pool=[u for u in bank if u.get('kind')=='fx' and Path(u['path']).is_file()][:100]
  if pool and events:
   try:
    astra.select('low')
    result=astra.decide('为每个动画动作选择音效。候选仅提供名称和秒数，不能声称已听音。优先语义与短促效果，排除人声、配乐和不确定项。index 为零基序号，无匹配返回 -1。',[dict(event=k,files=[[Path(u['name']).name[:65],u['seconds']] for u in pool]) for k in events],dict(index='integer'))
    suggested={k:pool[r['index']] for k,r in zip(events,result) if 0<=r['index']<len(pool)}
   except Exception:notice=' · Agent 未完成，保留本地匹配'
 ok=skip=0
 for row in rows:
  if row['id'] not in (ids or []) or row.get('placed') or row.get('uncertain'):continue
  try:
   opts=[u for u in bank if u.get('kind')=='fx' and re.search(SOUNDS[row['event']],u['name'],re.I) and Path(u['path']).is_file()]
   if row['event'] in suggested:opts=[suggested[row['event']]]
   if not opts:row['status']='未匹配';skip+=1;continue
   contexts.verify(w);h,data=direct.current(w,allow_empty=True)
   if not any(r[0]==row['lane'] and direct.frames(r)==(row['start'],row['end']) and os.path.normcase(r[6])==os.path.normcase(row['video']) for r in data):
    row['status']='画面已变化';skip+=1;continue
   u=min(opts,key=lambda u:abs(u['seconds']-.4))
   a=row['at'];b=min(row['end'],a+max(1,round(min(1.3,u['seconds'])*fps())))
   lane=direct.free_lane(h,data,'A',a,b)
   item=dict(a=a,b=b,kind='fx',source=u['path'],sourceKey=u.get('sourceKey') or studio.media_key(Path(u['path'])))
   sound.prepare_audio(w,item)
   row.update(uncertain=True,status='需核对写入');save(f,rows)
   direct.put(w,h,[(lane,a,b,Path(item['file']))],data)
   row.update(placed=True,status=lane+' · '+u['name'],uncertain=False)
   ok+=1
  except Exception:
   if not row.get('uncertain'):row['status']='待重试'
   skip+=1
  finally:save(f,rows)
 return dict(message=f'动画音效已铺 {ok} 段 · 待补 {skip} 段'+notice)
